#!/usr/bin/env python3
"""Capture every V06 color frame before any label or event-quality filtering."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
import threading
import time
from collections import Counter
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import cv2

from color_presence_gate import (
    ColorGateConfig,
    config_as_dict,
    detect_target_presence_detailed,
)
from dataset import (
    CAPTURE_SPLITS,
    SESSION_ID_PATTERN,
    V06_COLLECTION_VERSION,
    CameraConfig,
    camera_control_manifest,
    camera_status,
    open_camera,
    utc_now_text,
)


CAMERA_MOTIONS = ("fixed", "pan", "tilt", "pan_tilt", "handheld_proxy")
MOTION_SPEED_BINS = ("slow", "medium", "fast")
DEFAULT_OUTPUT_ROOT = Path("ai/v06_raw_private")
CELL_GUIDE_ORDER = tuple(
    (cell_x, cell_y)
    for cell_y in range(8)
    for cell_x in (range(8) if cell_y % 2 == 0 else range(7, -1, -1))
)


class BrowserPreviewState:
    """Local-only MJPEG Preview와 명시적 Start/Stop 상태."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.jpeg: bytes | None = None
        self.start_requested = False
        self.stop_requested = False
        self.running = True

    def update_jpeg(self, jpeg: bytes) -> None:
        with self.lock:
            self.jpeg = jpeg

    def snapshot(self) -> tuple[bytes | None, bool]:
        with self.lock:
            return self.jpeg, self.running


class BrowserPreviewHandler(BaseHTTPRequestHandler):
    server: "BrowserPreviewServer"

    def log_message(self, format: str, *args) -> None:
        return

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            body = """<!doctype html>
<html><head><meta charset=\"utf-8\"><title>DEMO_BLUE_01 Camera</title>
<style>body{background:#111;color:#eee;font-family:sans-serif;text-align:center}
img{max-width:94vw;max-height:78vh;border:2px solid #666}
button{font-size:24px;padding:12px 28px;margin:12px}.start{background:#2a5;color:white}
.stop{background:#b33;color:white}</style></head><body>
<h2>DEMO_BLUE_01 Raw-preserving Capture</h2>
<img src=\"/stream.mjpg\"><div>
<button class=\"start\" onclick=\"location.href='/action?cmd=start'\">Start recording</button>
<button class=\"stop\" onclick=\"location.href='/action?cmd=stop'\">Stop / cancel</button>
</div><p>Start 후 모든 Frame을 저장합니다. NEXT Cell과 marker_area를 영상에서 확인하세요.</p>
</body></html>""".encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if parsed.path == "/action":
            command = parse_qs(parsed.query).get("cmd", [""])[0]
            with self.server.state.lock:
                if command == "start":
                    self.server.state.start_requested = True
                    self.server.state.stop_requested = False
                elif command == "stop":
                    self.server.state.stop_requested = True
            self.send_response(HTTPStatus.SEE_OTHER)
            self.send_header("Location", "/")
            self.end_headers()
            return
        if parsed.path == "/stream.mjpg":
            self.send_response(HTTPStatus.OK)
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
            self.send_header("Pragma", "no-cache")
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
            self.end_headers()
            try:
                while True:
                    jpeg, running = self.server.state.snapshot()
                    if not running:
                        break
                    if jpeg is not None:
                        self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\n")
                        self.wfile.write(f"Content-Length: {len(jpeg)}\r\n\r\n".encode())
                        self.wfile.write(jpeg)
                        self.wfile.write(b"\r\n")
                    time.sleep(0.05)
            except (BrokenPipeError, ConnectionResetError):
                pass
            return
        if parsed.path == "/snapshot.jpg":
            jpeg, running = self.server.state.snapshot()
            if jpeg is None or not running:
                self.send_error(HTTPStatus.SERVICE_UNAVAILABLE, "Preview frame not ready")
                return
            self.send_response(HTTPStatus.OK)
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(jpeg)))
            self.end_headers()
            self.wfile.write(jpeg)
            return
        self.send_error(HTTPStatus.NOT_FOUND)


class BrowserPreviewServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address: tuple[str, int], state: BrowserPreviewState):
        self.state = state
        super().__init__(address, BrowserPreviewHandler)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_json_atomic(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def write_png_atomic(path: Path, frame_bgr) -> None:
    encoded_ok, encoded = cv2.imencode(".png", frame_bgr, [cv2.IMWRITE_PNG_COMPRESSION, 3])
    if not encoded_ok:
        raise RuntimeError(f"원본 PNG 인코딩 실패: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_bytes(encoded.tobytes())
    temporary.replace(path)


def validate_session_arguments(args: argparse.Namespace) -> None:
    if not SESSION_ID_PATTERN.fullmatch(args.session_id):
        raise ValueError("session-id는 소문자·숫자·_·-만 사용한 1~64자여야 합니다.")
    if args.capture_split not in CAPTURE_SPLITS:
        raise ValueError("capture-split은 train/validation/test 중 하나여야 합니다.")
    if args.frame_count < 2:
        raise ValueError("event pair 생성을 위해 frame-count는 2 이상이어야 합니다.")
    if args.target_present_ground_truth not in (0, 1):
        raise ValueError("target-present-ground-truth는 0 또는 1이어야 합니다.")
    if args.guide_balanced_cells and not args.target_present_ground_truth:
        raise ValueError("balanced Cell 안내는 Target Session에서만 사용할 수 있습니다.")
    if args.guide_cell_goal <= 0:
        raise ValueError("guide-cell-goal은 1 이상이어야 합니다.")
    if args.guide_area_minimum < 0 or args.guide_area_maximum <= args.guide_area_minimum:
        raise ValueError("guide area 범위가 올바르지 않습니다.")
    if not 0 <= args.browser_port <= 65535:
        raise ValueError("browser-port는 0~65535여야 합니다.")
    if args.profile_id == "DEMO_BLUE_01":
        if args.camera_motion != "fixed":
            raise ValueError("DEMO_BLUE_01은 camera-motion=fixed여야 합니다.")
        if args.motion_speed_bin not in {"slow", "medium"}:
            raise ValueError("DEMO_BLUE_01은 slow/medium만 허용합니다.")
    if args.capture_split == "test" and not args.allow_test_capture:
        raise RuntimeError(
            "Test 촬영은 Validation Lock과 A 확인 전 잠겨 있습니다. 승인된 새 Test Lock을 "
            "만들 때만 --allow-test-capture를 명시하세요."
        )


def finalize_session(
    *,
    staging_directory: Path,
    final_directory: Path,
    args: argparse.Namespace,
    config: CameraConfig,
    color_config: ColorGateConfig,
    frame_records: list[dict[str, object]],
    guided_cell_counts: Counter[tuple[int, int]],
    completed: bool,
) -> None:
    if len(frame_records) < 2:
        raise RuntimeError("저장된 원본 Frame이 2장 미만이라 Session을 완료할 수 없습니다.")
    frame_indices = [int(record["current_frame_index"]) for record in frame_records]
    if frame_indices != list(range(len(frame_records))):
        raise RuntimeError("원본 Frame index가 연속적이지 않습니다.")
    session = {
        "collection_version": V06_COLLECTION_VERSION,
        "session_id": args.session_id,
        "capture_split": args.capture_split,
        "target_present_ground_truth": args.target_present_ground_truth,
        "label_source": (
            "TARGET_MARKER" if args.target_present_ground_truth else "NO_TARGET"
        ),
        "camera_motion": args.camera_motion,
        "motion_speed_bin": args.motion_speed_bin,
        "environment_note": args.environment_note,
        "profile_id": args.profile_id or None,
        "created_at_utc": frame_records[0]["captured_at_utc"],
        "finalized_at_utc": utc_now_text(),
        "capture_completed_requested_count": completed,
        "requested_frame_count": args.frame_count,
        "stored_frame_count": len(frame_records),
        "raw_preservation": {
            "format": "lossless_png_sequence",
            "all_frames_after_start_preserved": True,
            "pair_rule": "previous=current_index-1,current=current_index",
            "online_quality_filtering": False,
            "online_label_filtering": False,
        },
        "capture_guidance": {
            "balanced_cell_overlay_enabled": args.guide_balanced_cells,
            "cell_goal_display_only": args.guide_cell_goal,
            "marker_area_display_range": [
                args.guide_area_minimum,
                args.guide_area_maximum,
            ],
            "frame_storage_depends_on_guidance": False,
            "browser_preview_port": args.browser_port or None,
            "color_cell_frame_counts": {
                f"{cell_x},{cell_y}": guided_cell_counts[(cell_x, cell_y)]
                for cell_y in range(8)
                for cell_x in range(8)
            },
        },
        "camera": {
            **asdict(config),
            "controls": camera_control_manifest(config),
        },
        "color_gate_candidate": config_as_dict(color_config),
        "frames_manifest": "frames.json",
        "external_test_lock_note": (
            "test split is locked at capture and must never enter train/validation/calibration"
            if args.capture_split == "test"
            else "not_external_test"
        ),
    }
    write_json_atomic(staging_directory / "frames.json", frame_records)
    write_json_atomic(staging_directory / "session.json", session)
    if final_directory.exists():
        raise FileExistsError(f"Session 경로가 이미 있습니다: {final_directory}")
    staging_directory.replace(final_directory)


def capture_session(args: argparse.Namespace) -> Path:
    validate_session_arguments(args)
    output_root = args.output_root.resolve()
    final_directory = output_root / args.session_id
    if final_directory.exists():
        raise FileExistsError(f"기존 Session을 덮어쓸 수 없습니다: {final_directory}")
    output_root.mkdir(parents=True, exist_ok=True)
    staging_directory = Path(
        tempfile.mkdtemp(prefix=f".{args.session_id}.", dir=output_root)
    )
    config = CameraConfig(
        device=args.device,
        width=args.width,
        height=args.height,
        fps=args.fps,
        lock_v03_controls=args.lock_camera_controls,
    )
    color_config = ColorGateConfig(
        hue_low=args.hue_low,
        hue_high=args.hue_high,
        saturation_minimum=args.saturation_minimum,
        value_minimum=args.value_minimum,
        minimum_area=args.minimum_area,
        maximum_area=args.maximum_area,
    )
    capture = open_camera(config)
    print(f"카메라: {camera_status(capture, config.device)}")
    browser_state: BrowserPreviewState | None = None
    browser_server: BrowserPreviewServer | None = None
    browser_thread: threading.Thread | None = None
    if args.browser_port:
        browser_state = BrowserPreviewState()
        browser_server = BrowserPreviewServer(("127.0.0.1", args.browser_port), browser_state)
        browser_thread = threading.Thread(target=browser_server.serve_forever, daemon=True)
        browser_thread.start()
        print(
            f"브라우저 Preview: http://127.0.0.1:{browser_server.server_port} "
            "(Start recording / Stop 버튼)",
            flush=True,
        )
        if args.open_browser:
            subprocess.Popen(
                ["xdg-open", f"http://127.0.0.1:{browser_server.server_port}/"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
    else:
        print("원본 보존 촬영: s=시작, q=시작 전 취소/시작 후 조기 완료")
    preview_window = "V06 Raw-preserving Capture"
    mask_window = "V06 Shared Color Gate Mask"
    if not args.browser_port:
        cv2.namedWindow(preview_window, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(preview_window, 960, 720)
        cv2.moveWindow(preview_window, 40, 40)
        cv2.namedWindow(mask_window, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(mask_window, 480, 360)
        cv2.moveWindow(mask_window, 1020, 40)
        if hasattr(cv2, "WND_PROP_TOPMOST"):
            cv2.setWindowProperty(preview_window, cv2.WND_PROP_TOPMOST, 1)
            cv2.setWindowProperty(mask_window, cv2.WND_PROP_TOPMOST, 1)
    started = False
    completed = False
    frame_records: list[dict[str, object]] = []
    guided_cell_counts: Counter[tuple[int, int]] = Counter()
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                raise RuntimeError("카메라 Frame을 읽지 못했습니다.")
            detail, mask = detect_target_presence_detailed(frame, color_config)
            preview = frame.copy()
            preview_height, preview_width = preview.shape[:2]
            desired_cell = min(
                CELL_GUIDE_ORDER,
                key=lambda cell: (guided_cell_counts[cell], CELL_GUIDE_ORDER.index(cell)),
            )
            for grid_index in range(1, 8):
                grid_x = preview_width * grid_index // 8
                grid_y = preview_height * grid_index // 8
                cv2.line(preview, (grid_x, 0), (grid_x, preview_height - 1), (90, 90, 90), 1)
                cv2.line(preview, (0, grid_y), (preview_width - 1, grid_y), (90, 90, 90), 1)
            if detail.present and detail.center_x is not None and detail.center_y is not None:
                cell_x = min(7, detail.center_x * 8 // preview_width)
                cell_y = min(7, detail.center_y * 8 // preview_height)
                cv2.circle(preview, (detail.center_x, detail.center_y), 7, (0, 255, 255), 2)
                cv2.putText(
                    preview,
                    f"cell=({cell_x},{cell_y})",
                    (12, 58),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    (0, 255, 255),
                    2,
                )
            if args.guide_balanced_cells:
                desired_x, desired_y = desired_cell
                guide_x0 = desired_x * preview_width // 8
                guide_y0 = desired_y * preview_height // 8
                guide_x1 = (desired_x + 1) * preview_width // 8 - 1
                guide_y1 = (desired_y + 1) * preview_height // 8 - 1
                cv2.rectangle(
                    preview,
                    (guide_x0, guide_y0),
                    (guide_x1, guide_y1),
                    (255, 0, 255),
                    3,
                )
                minimum_count = min(guided_cell_counts[cell] for cell in CELL_GUIDE_ORDER)
                covered_count = sum(guided_cell_counts[cell] > 0 for cell in CELL_GUIDE_ORDER)
                area_ok = (
                    detail.present
                    and args.guide_area_minimum <= detail.area <= args.guide_area_maximum
                )
                cv2.putText(
                    preview,
                    f"NEXT=({desired_x},{desired_y}) cells={covered_count}/64 min={minimum_count}/{args.guide_cell_goal}",
                    (12, 86),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.58,
                    (255, 0, 255),
                    2,
                )
                cv2.putText(
                    preview,
                    f"marker_area={detail.area:.0f} {'OK' if area_ok else 'ADJUST DISTANCE/ANGLE'}",
                    (12, 112),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.58,
                    (0, 255, 0) if area_ok else (0, 0, 255),
                    2,
                )
            state = "CAPTURING" if started else "PRESS s TO START"
            cv2.putText(
                preview,
                f"{state} {len(frame_records)}/{args.frame_count} color={int(detail.present)}",
                (12, 30),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 255, 0) if started else (0, 255, 255),
                2,
            )
            if args.target_present_ground_truth == 0:
                phase_boundary = args.frame_count // 2
                if not started or len(frame_records) < phase_boundary:
                    phase_text = (
                        f"PHASE 1: EMPTY ONLY - DO NOT MOVE "
                        f"({len(frame_records)}/{phase_boundary})"
                    )
                    phase_color = (0, 0, 255)
                else:
                    phase_text = (
                        "PHASE 2: MOVE NON-BLUE HAND + WHITE OBJECT "
                        f"({len(frame_records) - phase_boundary}/"
                        f"{args.frame_count - phase_boundary})"
                    )
                    phase_color = (0, 255, 0)
                cv2.rectangle(preview, (5, 68), (preview_width - 5, 104), (0, 0, 0), -1)
                cv2.putText(
                    preview,
                    phase_text,
                    (12, 94),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.62,
                    phase_color,
                    2,
                )
            if browser_state is not None:
                encoded_ok, encoded = cv2.imencode(
                    ".jpg", preview, [cv2.IMWRITE_JPEG_QUALITY, 85]
                )
                if not encoded_ok:
                    raise RuntimeError("브라우저 Preview JPEG 인코딩 실패")
                encoded_bytes = encoded.tobytes()
                browser_state.update_jpeg(encoded_bytes)
                if args.preview_snapshot_output:
                    snapshot_path = args.preview_snapshot_output.resolve()
                    snapshot_path.parent.mkdir(parents=True, exist_ok=True)
                    temporary_snapshot = snapshot_path.with_name(
                        f".{snapshot_path.name}.tmp"
                    )
                    temporary_snapshot.write_bytes(encoded_bytes)
                    temporary_snapshot.replace(snapshot_path)
                key = 0xFF
            else:
                cv2.imshow(preview_window, preview)
                cv2.imshow(mask_window, mask)
                key = cv2.waitKey(1) & 0xFF
            if not started:
                if browser_state is not None and browser_state.stop_requested:
                    raise KeyboardInterrupt
                if key == ord("q"):
                    raise KeyboardInterrupt
                if browser_state is not None:
                    if not browser_state.start_requested:
                        continue
                elif key != ord("s"):
                    continue
                started = True

            frame_index = len(frame_records)
            captured_at_utc = utc_now_text()
            monotonic_ns = time.monotonic_ns()
            relative_path = Path("frames") / f"frame_{frame_index:06d}.png"
            frame_path = staging_directory / relative_path
            write_png_atomic(frame_path, frame)
            frame_records.append(
                {
                    "capture_session_id": args.session_id,
                    "capture_split": args.capture_split,
                    "frame_sequence_index": frame_index,
                    "previous_frame_index": frame_index - 1 if frame_index else None,
                    "current_frame_index": frame_index,
                    "captured_at_utc": captured_at_utc,
                    "monotonic_ns": monotonic_ns,
                    "camera_fps": args.fps,
                    "camera_motion": args.camera_motion,
                    "motion_speed_bin": args.motion_speed_bin,
                    "target_present_ground_truth": args.target_present_ground_truth,
                    "label_source": (
                        "TARGET_MARKER" if args.target_present_ground_truth else "NO_TARGET"
                    ),
                    "frame_relative_path": relative_path.as_posix(),
                    "frame_sha256": sha256_file(frame_path),
                    "color_gate_preview_present": detail.present,
                    "color_gate_preview_area": detail.area,
                }
            )
            if (
                args.guide_balanced_cells
                and detail.present
                and detail.center_x is not None
                and detail.center_y is not None
            ):
                stored_cell_x = min(7, detail.center_x * 8 // preview_width)
                stored_cell_y = min(7, detail.center_y * 8 // preview_height)
                guided_cell_counts[(stored_cell_x, stored_cell_y)] += 1
            if len(frame_records) >= args.frame_count:
                completed = True
                break
            if (
                browser_state is not None
                and browser_state.stop_requested
                and len(frame_records) >= 2
            ):
                break
            if key == ord("q") and len(frame_records) >= 2:
                break
    except KeyboardInterrupt:
        if not frame_records:
            shutil.rmtree(staging_directory, ignore_errors=True)
            raise RuntimeError("촬영 시작 전에 취소했습니다.") from None
    finally:
        capture.release()
        if browser_state is not None:
            with browser_state.lock:
                browser_state.running = False
        if browser_server is not None:
            browser_server.shutdown()
            browser_server.server_close()
        if browser_thread is not None:
            browser_thread.join(timeout=2.0)
        if not args.browser_port:
            cv2.destroyAllWindows()

    finalize_session(
        staging_directory=staging_directory,
        final_directory=final_directory,
        args=args,
        config=config,
        color_config=color_config,
        frame_records=frame_records,
        guided_cell_counts=guided_cell_counts,
        completed=completed,
    )
    print(f"[SAVED] {final_directory} ({len(frame_records)} raw frames)")
    return final_directory


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="V06 원본 보존 연속 Session 수집")
    parser.add_argument("--session-id", required=True)
    parser.add_argument("--capture-split", choices=sorted(CAPTURE_SPLITS), required=True)
    parser.add_argument("--target-present-ground-truth", type=int, choices=(0, 1), required=True)
    parser.add_argument("--camera-motion", choices=CAMERA_MOTIONS, required=True)
    parser.add_argument("--motion-speed-bin", choices=MOTION_SPEED_BINS, required=True)
    parser.add_argument("--environment-note", required=True)
    parser.add_argument("--profile-id", default="")
    parser.add_argument("--frame-count", type=int, default=300)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    parser.add_argument("--allow-test-capture", action="store_true")
    parser.add_argument("--device", type=int, default=2)
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=480)
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--lock-camera-controls", action=argparse.BooleanOptionalAction, default=False)
    parser.add_argument("--hue-low", type=int, default=88)
    parser.add_argument("--hue-high", type=int, default=118)
    parser.add_argument("--saturation-minimum", type=int, default=120)
    parser.add_argument("--value-minimum", type=int, default=100)
    parser.add_argument("--minimum-area", type=float, default=250.0)
    parser.add_argument("--maximum-area", type=float, default=12_000.0)
    parser.add_argument(
        "--guide-balanced-cells",
        action="store_true",
        help="저장과 무관한 8x8 최소 누적 Cell 안내 Overlay 표시",
    )
    parser.add_argument("--guide-cell-goal", type=int, default=20)
    parser.add_argument("--guide-area-minimum", type=float, default=900.0)
    parser.add_argument("--guide-area-maximum", type=float, default=2500.0)
    parser.add_argument(
        "--browser-port",
        type=int,
        default=0,
        help="0이면 OpenCV 창, 1~65535면 localhost MJPEG 브라우저 Preview",
    )
    parser.add_argument(
        "--open-browser",
        action="store_true",
        help="browser-port URL을 기본 브라우저에서 자동으로 연다",
    )
    parser.add_argument(
        "--preview-snapshot-output",
        type=Path,
        help="브라우저 Preview 최신 화면을 JPEG로 계속 갱신하는 진단 경로",
    )
    return parser.parse_args()


if __name__ == "__main__":
    capture_session(parse_args())
