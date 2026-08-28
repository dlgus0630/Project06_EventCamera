#!/usr/bin/env python3
"""Collect contiguous target/no-target sequences for A's temporal gate.

The existing balanced-dataset collectors intentionally skip frames with a
cooldown and quality gate. This tool has a different contract: after the user
presses S, every adjacent-frame difference is retained and
frame_sequence_index is exactly 1, 2, ..., N.
"""

from __future__ import annotations

import argparse
import json
import tempfile
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from dataset import (
    BASE_SPEC_VERSION,
    COLLECTION_VERSION,
    SUPPORTED_COLLECTION_VERSIONS,
    LABEL_SOURCE_TARGET_MARKER,
    CameraConfig,
    CaptureMetadata,
    TargetDetection,
    build_audit_image,
    build_event_tensor,
    build_one_hot_heatmap,
    camera_control_manifest,
    camera_status,
    detect_target_marker,
    frame_to_gray64,
    map_source_to_label,
    open_camera,
    save_dataset_sample,
    save_no_target_sample,
    utc_now_text,
    validate_dataset_sample,
    validate_no_target_sample,
    write_session_manifest,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_ROOT = ROOT / "ai/temporal_sequences_v03_private"
MINIMUM_SEQUENCE_FRAMES = 60
MAXIMUM_SEQUENCE_FRAMES = 120
SEQUENCE_KINDS = ("target", "no-target")


@dataclass
class SequenceRecord:
    input_tensor: np.ndarray
    frame_bgr: np.ndarray
    target_mask: np.ndarray
    detection: TargetDetection | None
    captured_at_utc: str


def validate_sequence_length(frame_count: int) -> None:
    if not MINIMUM_SEQUENCE_FRAMES <= frame_count <= MAXIMUM_SEQUENCE_FRAMES:
        raise ValueError(
            f"연속 시퀀스는 {MINIMUM_SEQUENCE_FRAMES}~"
            f"{MAXIMUM_SEQUENCE_FRAMES}프레임이어야 합니다: {frame_count}"
        )


def require_consecutive_indices(indices: list[int], expected_count: int) -> None:
    expected = list(range(1, expected_count + 1))
    if indices != expected:
        raise ValueError(
            "frame_sequence_index가 1씩 증가하지 않습니다: "
            f"처음={indices[:5]}, 마지막={indices[-5:]}"
        )


def tensor_statistics(records: list[SequenceRecord]) -> dict[str, object]:
    active = np.asarray(
        [np.count_nonzero(record.input_tensor) for record in records],
        dtype=np.float64,
    )
    event_count = np.asarray(
        [record.input_tensor.astype(np.int64).sum() for record in records],
        dtype=np.float64,
    )

    def summary(values: np.ndarray) -> dict[str, float | int]:
        return {
            "minimum": int(values.min()),
            "mean": float(values.mean()),
            "median": float(np.median(values)),
            "p90": float(np.percentile(values, 90)),
            "maximum": int(values.max()),
        }

    return {
        "active_pixel_count": summary(active),
        "event_count": summary(event_count),
    }


def validate_zero_event_target_sample(sample_path: Path) -> list[int]:
    """Validate a target-labeled temporal frame while allowing an empty tensor."""
    required = {
        "input_tensor",
        "label_heatmap",
        "source_xy",
        "heatmap_xy",
        "target_xy",
        "frame_size_wh",
        "active_pixel_count",
        "label_source",
        "capture_session_id",
        "frame_sequence_index",
        "audit_image_relative_path",
    }
    with np.load(sample_path, allow_pickle=False) as sample:
        missing = sorted(required - set(sample.files))
        if missing:
            raise ValueError(f"{sample_path}: 필수 필드 누락 {missing}")
        tensor = sample["input_tensor"]
        if tensor.shape != (64, 64, 2) or tensor.dtype != np.int8:
            raise ValueError(f"{sample_path}: input_tensor 형상/dtype 오류")
        if np.count_nonzero(tensor) != 0:
            raise ValueError(f"{sample_path}: zero-event 전용 검증 경로 오류")
        if int(sample["active_pixel_count"]) != 0:
            raise ValueError(f"{sample_path}: active_pixel_count가 0이 아닙니다.")
        label_heatmap = sample["label_heatmap"]
        if (
            label_heatmap.shape != (8, 8)
            or label_heatmap.dtype != np.float32
            or not np.isclose(float(label_heatmap.sum()), 1.0)
        ):
            raise ValueError(f"{sample_path}: target one-hot label 오류")
        if str(sample["label_source"].item()) != LABEL_SOURCE_TARGET_MARKER:
            raise ValueError(f"{sample_path}: label_source 오류")

        source_x, source_y = (int(value) for value in sample["source_xy"])
        frame_width, frame_height = (
            int(value) for value in sample["frame_size_wh"]
        )
        expected = map_source_to_label(
            source_x,
            source_y,
            frame_width=frame_width,
            frame_height=frame_height,
        )
        target_xy = [int(value) for value in sample["target_xy"]]
        heatmap_xy = [int(value) for value in sample["heatmap_xy"]]
        if target_xy != [expected.target_x, expected.target_y]:
            raise ValueError(f"{sample_path}: target_xy 불일치")
        if heatmap_xy != [expected.heatmap_x, expected.heatmap_y]:
            raise ValueError(f"{sample_path}: heatmap_xy 불일치")
        if float(label_heatmap[expected.heatmap_y, expected.heatmap_x]) != 1.0:
            raise ValueError(f"{sample_path}: one-hot 위치 불일치")

        audit_relative = Path(str(sample["audit_image_relative_path"].item()))
        if (
            audit_relative.is_absolute()
            or ".." in audit_relative.parts
            or not (sample_path.parent / audit_relative).is_file()
        ):
            raise ValueError(f"{sample_path}: Audit 이미지 경로 오류")
    return target_xy


def verify_sequence_directory(
    sequence_directory: Path,
    kind: str,
    expected_frames: int,
) -> dict[str, object]:
    validate_sequence_length(expected_frames)
    sample_paths = sorted(sequence_directory.glob("sample_*.npz"))
    if len(sample_paths) != expected_frames:
        raise ValueError(
            f"{sequence_directory}: NPZ {len(sample_paths)}개, "
            f"필요 {expected_frames}개"
        )

    indices: list[int] = []
    active_values: list[int] = []
    event_values: list[int] = []
    target_xy: list[list[int]] = []
    session_ids: set[str] = set()
    for sample_path in sample_paths:
        if kind == "target":
            with np.load(sample_path, allow_pickle=False) as sample:
                zero_event = np.count_nonzero(sample["input_tensor"]) == 0
            if zero_event:
                target_xy.append(validate_zero_event_target_sample(sample_path))
            else:
                info = validate_dataset_sample(sample_path)
                target_xy.append([info.target_x, info.target_y])
        elif kind == "no-target":
            info = validate_no_target_sample(sample_path)
        else:
            raise ValueError(f"지원하지 않는 kind: {kind}")

        with np.load(sample_path, allow_pickle=False) as sample:
            index = int(sample["frame_sequence_index"])
            tensor = sample["input_tensor"]
            indices.append(index)
            active_values.append(int(np.count_nonzero(tensor)))
            event_values.append(int(tensor.astype(np.int64).sum()))
            session_ids.add(str(sample["capture_session_id"].item()))

    require_consecutive_indices(indices, expected_frames)
    if len(session_ids) != 1:
        raise ValueError(f"시퀀스 안에 session_id가 섞였습니다: {session_ids}")

    return {
        "frame_sequence_index_start": indices[0],
        "frame_sequence_index_end": indices[-1],
        "frame_sequence_index_step": 1,
        "capture_session_id": next(iter(session_ids)),
        "active_pixel_median": float(np.median(active_values)),
        "event_count_median": float(np.median(event_values)),
        "target_xy": target_xy,
    }


def save_completed_sequence(
    *,
    records: list[SequenceRecord],
    kind: str,
    sequence_id: str,
    output_root: Path,
    config: CameraConfig,
    noise_threshold: int,
    capture_split: str,
    environment_note: str,
    detector_settings: dict[str, float | int],
    collection_version: str = COLLECTION_VERSION,
    model_version: str = "model_v03",
    candidate_selection_allowed: bool = False,
) -> Path:
    frame_count = len(records)
    validate_sequence_length(frame_count)
    final_directory = output_root / sequence_id
    if final_directory.exists():
        raise FileExistsError(
            f"시퀀스 경로가 이미 존재합니다. 새 ID를 사용하세요: {final_directory}"
        )
    output_root.mkdir(parents=True, exist_ok=True)

    session_metadata = CaptureMetadata(
        session_id=sequence_id,
        split=capture_split,
        frame_sequence_index=1,
        camera_device=config.device,
        camera_fps=float(config.fps),
        environment_note=environment_note,
        collection_version=collection_version,
    )
    settings = {
        "purpose": "A_PS_TEMPORAL_GATE_N_R_TUNING",
        "sequence_contract": {
            "contiguous": True,
            "frame_count": frame_count,
            "frame_sequence_index_start": 1,
            "frame_sequence_index_step": 1,
            "event_tensor_time_model": "single_adjacent_frame_difference",
            "nominal_frame_period_ms": 1000.0 / config.fps,
            "training_allowed": False,
            "candidate_selection_allowed": candidate_selection_allowed,
        },
        "camera": {
            "device": config.device,
            "width": config.width,
            "height": config.height,
            "fps": config.fps,
            "controls": camera_control_manifest(config),
        },
        "event_noise_threshold": noise_threshold,
        "target_detector": detector_settings,
        "audit_images": True,
    }

    with tempfile.TemporaryDirectory(
        prefix=f".{sequence_id}.",
        dir=output_root,
    ) as staging_text:
        staging_directory = Path(staging_text)
        write_session_manifest(
            staging_directory,
            metadata=session_metadata,
            sample_kind="target" if kind == "target" else "no_target",
            settings=settings,
        )

        for index, record in enumerate(records, start=1):
            frame_height, frame_width = record.frame_bgr.shape[:2]
            metadata = CaptureMetadata(
                session_id=sequence_id,
                split=capture_split,
                frame_sequence_index=index,
                camera_device=config.device,
                camera_fps=float(config.fps),
                environment_note=environment_note,
                captured_at_utc=record.captured_at_utc,
                collection_version=collection_version,
            )
            audit_image = build_audit_image(
                record.frame_bgr,
                record.target_mask,
            )
            if kind == "target":
                if record.detection is None:
                    raise ValueError("표적 시퀀스에 검출되지 않은 프레임이 있습니다.")
                label = map_source_to_label(
                    record.detection.center_x,
                    record.detection.center_y,
                    frame_width=frame_width,
                    frame_height=frame_height,
                )
                save_dataset_sample(
                    output_directory=staging_directory,
                    sample_index=index,
                    input_tensor=record.input_tensor,
                    label_heatmap=build_one_hot_heatmap(label),
                    label=label,
                    frame_width=frame_width,
                    frame_height=frame_height,
                    noise_threshold=noise_threshold,
                    capture_metadata=metadata,
                    audit_image=audit_image,
                    target_marker_area=record.detection.area,
                )
            else:
                if record.detection is not None:
                    raise ValueError("무표적 시퀀스에 파란 표적이 검출됐습니다.")
                save_no_target_sample(
                    output_directory=staging_directory,
                    sample_index=index,
                    input_tensor=record.input_tensor,
                    frame_width=frame_width,
                    frame_height=frame_height,
                    noise_threshold=noise_threshold,
                    capture_metadata=metadata,
                    audit_image=audit_image,
                )

        verification = verify_sequence_directory(
            staging_directory,
            kind,
            frame_count,
        )
        summary = {
            "document_id": (
                "B_TEMPORAL_GATE_VALIDATION_SUMMARY_V04"
                if candidate_selection_allowed
                else "B_TEMPORAL_SEQUENCE_SUMMARY_V03"
            ),
            "base_spec_version": BASE_SPEC_VERSION,
            "collection_version": collection_version,
            "model_version": model_version,
            "sequence_id": sequence_id,
            "kind": kind,
            "purpose": (
                "Validation-only SCORE_TH/N/R selection; never use for training"
                if candidate_selection_allowed
                else "A PS temporal gate N/R tuning; never use for retraining"
            ),
            "training_allowed": False,
            "candidate_selection_allowed": candidate_selection_allowed,
            "frame_count": frame_count,
            "camera_fps": config.fps,
            "event_tensor_time_model": "single_adjacent_frame_difference",
            "nominal_frame_period_ms": 1000.0 / config.fps,
            "statistics": tensor_statistics(records),
            "verification": verification,
        }
        (staging_directory / "sequence_summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        staging_directory.replace(final_directory)

    return final_directory


def draw_preview(
    frame: np.ndarray,
    *,
    kind: str,
    detection: TargetDetection | None,
    active_pixel_count: int,
    captured: int,
    requested: int,
    capturing: bool,
) -> np.ndarray:
    preview = frame.copy()
    if kind == "target":
        valid_condition = detection is not None
        condition_text = "BLUE TARGET DETECTED" if detection else "TARGET NOT DETECTED"
    else:
        valid_condition = detection is None
        condition_text = "NO BLUE TARGET" if detection is None else "TARGET PRESENT"

    color = (0, 210, 0) if valid_condition else (0, 0, 255)
    state = f"REC {captured}/{requested}" if capturing else "READY - PRESS S"
    cv2.rectangle(preview, (0, 0), (frame.shape[1], 92), (15, 20, 32), -1)
    cv2.putText(
        preview,
        f"{state}  |  {condition_text}",
        (14, 34),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.72,
        color,
        2,
    )
    cv2.putText(
        preview,
        f"ACTIVE={active_pixel_count}  |  Q=CANCEL",
        (14, 70),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.62,
        (255, 255, 255),
        2,
    )
    if detection is not None:
        cv2.drawMarker(
            preview,
            (detection.center_x, detection.center_y),
            (0, 255, 0),
            markerType=cv2.MARKER_CROSS,
            markerSize=24,
            thickness=2,
        )
    return preview


def collect(args: argparse.Namespace) -> None:
    validate_sequence_length(args.frames)
    if args.kind == "no-target" and args.min_motion_median_active < 1:
        raise ValueError("--min-motion-median-active는 1 이상이어야 합니다.")

    config = CameraConfig(
        device=args.device,
        width=args.width,
        height=args.height,
        fps=args.fps,
        lock_v03_controls=args.lock_v03_camera_controls,
    )
    detector_settings: dict[str, float | int] = {
        "hue_low": args.target_hue_low,
        "hue_high": args.target_hue_high,
        "saturation_minimum": args.target_sat_min,
        "value_minimum": args.target_val_min,
        "minimum_area": args.target_min_area,
        "maximum_area": args.target_max_area,
    }
    capture = open_camera(config)
    print(f"카메라 확인 통과: {camera_status(capture, config.device)}")
    print(
        f"시퀀스: {args.sequence_id} / kind={args.kind} / "
        f"{args.frames} contiguous frames"
    )
    print("준비가 되면 Preview 창에서 S를 누르세요. Q는 취소입니다.")
    if args.kind == "no-target":
        print("파란 라벨은 치우고 손·흰 물체·배경을 계속 움직이세요.")
    else:
        print("파란 라벨 표적을 화면 안에서 계속 움직이세요. 검출이 끊기면 재시작됩니다.")

    ok, first_frame = capture.read()
    if not ok:
        capture.release()
        raise RuntimeError("첫 번째 카메라 프레임을 읽지 못했습니다.")
    previous_gray64 = frame_to_gray64(first_frame)
    records: list[SequenceRecord] = []
    capturing = False

    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                raise RuntimeError("카메라 프레임을 읽지 못했습니다.")
            current_gray64 = frame_to_gray64(frame)
            input_tensor = build_event_tensor(
                previous_gray64,
                current_gray64,
                noise_threshold=args.threshold,
            )
            previous_gray64 = current_gray64
            detection, target_mask = detect_target_marker(
                frame,
                hue_low=args.target_hue_low,
                hue_high=args.target_hue_high,
                saturation_minimum=args.target_sat_min,
                value_minimum=args.target_val_min,
                minimum_area=args.target_min_area,
                maximum_area=args.target_max_area,
            )
            active_pixel_count = int(np.count_nonzero(input_tensor))
            preview = draw_preview(
                frame,
                kind=args.kind,
                detection=detection,
                active_pixel_count=active_pixel_count,
                captured=len(records),
                requested=args.frames,
                capturing=capturing,
            )
            cv2.imshow("V04 Contiguous Sequence Collection", preview)
            cv2.imshow("Blue Target Mask", target_mask)
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                print("촬영을 취소했습니다. 파일은 저장하지 않았습니다.")
                return

            if not capturing:
                if key != ord("s"):
                    continue
                if args.kind == "target" and detection is None:
                    print("시작 보류: 파란 표적이 검출되지 않습니다.")
                    continue
                if args.kind == "no-target" and detection is not None:
                    print("시작 보류: 파란 표적을 화면에서 치워 주세요.")
                    continue
                records.clear()
                capturing = True
                previous_gray64 = current_gray64
                print("연속 촬영 시작: 다음 프레임부터 하나도 건너뛰지 않고 저장합니다.")
                continue

            invalid_target_state = (
                args.kind == "target" and detection is None
            ) or (
                args.kind == "no-target" and detection is not None
            )
            if invalid_target_state:
                records.clear()
                capturing = False
                print(
                    "시퀀스 무효: 표적 존재 조건이 중간에 바뀌었습니다. "
                    "저장하지 않았습니다. 상태를 맞춘 뒤 S로 다시 시작하세요."
                )
                continue
            records.append(
                SequenceRecord(
                    input_tensor=input_tensor.copy(),
                    frame_bgr=frame.copy(),
                    target_mask=target_mask.copy(),
                    detection=detection,
                    captured_at_utc=utc_now_text(),
                )
            )
            if len(records) < args.frames:
                continue

            statistics = tensor_statistics(records)
            median_active = float(
                statistics["active_pixel_count"]["median"]  # type: ignore[index]
            )
            if (
                args.kind == "no-target"
                and median_active < args.min_motion_median_active
            ):
                records.clear()
                capturing = False
                print(
                    "시퀀스 무효: motion Event가 부족합니다. "
                    f"median active={median_active:.1f}, "
                    f"필요={args.min_motion_median_active}. "
                    "움직임을 더 크게 한 뒤 S로 다시 시작하세요."
                )
                continue

            output_directory = save_completed_sequence(
                records=records,
                kind=args.kind,
                sequence_id=args.sequence_id,
                output_root=args.output_root,
                config=config,
                noise_threshold=args.threshold,
                capture_split=args.capture_split,
                environment_note=args.environment_note,
                detector_settings=detector_settings,
                collection_version=args.collection_version,
                model_version=args.model_version,
                candidate_selection_allowed=args.candidate_selection_allowed,
            )
            print(f"[PASS] 연속 시퀀스 저장 완료: {output_directory}")
            print(
                f"[PASS] frame_sequence_index=1..{args.frames}, step=1 / "
                f"median active={median_active:.1f}"
            )
            return
    finally:
        capture.release()
        cv2.destroyAllWindows()


def run_self_test() -> None:
    for valid_count in (60, 90, 120):
        validate_sequence_length(valid_count)
        require_consecutive_indices(list(range(1, valid_count + 1)), valid_count)
    for invalid_count in (0, 59, 121):
        try:
            validate_sequence_length(invalid_count)
        except ValueError:
            pass
        else:
            raise AssertionError(f"잘못된 frame_count 허용: {invalid_count}")
    try:
        require_consecutive_indices([1, 2, 4], 3)
    except ValueError:
        pass
    else:
        raise AssertionError("불연속 index를 허용했습니다.")

    dark = np.zeros((64, 64), dtype=np.uint8)
    bright = dark.copy()
    bright[16:24, 16:24] = 64
    tensor = build_event_tensor(dark, bright, noise_threshold=8)
    records = [
        SequenceRecord(
            input_tensor=tensor,
            frame_bgr=np.zeros((8, 8, 3), dtype=np.uint8),
            target_mask=np.zeros((8, 8), dtype=np.uint8),
            detection=None,
            captured_at_utc=utc_now_text(),
        )
        for _ in range(60)
    ]
    statistics = tensor_statistics(records)
    assert statistics["active_pixel_count"]["median"] == 64.0  # type: ignore[index]
    print("[PASS] 60~120 frame 범위 검증")
    print("[PASS] frame_sequence_index 연속성 검증")
    print("[PASS] Event 통계 검증")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="A temporal gate용 연속 Event Tensor 시퀀스 수집기"
    )
    parser.add_argument("--mode", choices=("collect", "self-test"), default="collect")
    parser.add_argument("--kind", choices=SEQUENCE_KINDS)
    parser.add_argument("--sequence-id")
    parser.add_argument("--frames", type=int, default=90)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    parser.add_argument(
        "--collection-version",
        choices=tuple(sorted(SUPPORTED_COLLECTION_VERSIONS)),
        default=COLLECTION_VERSION,
    )
    parser.add_argument(
        "--model-version",
        choices=("model_v03", "model_v04"),
        default="model_v03",
    )
    parser.add_argument(
        "--candidate-selection-allowed",
        action=argparse.BooleanOptionalAction,
        default=False,
    )
    parser.add_argument("--device", type=int, default=2)
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=480)
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--threshold", type=int, default=8)
    parser.add_argument(
        "--capture-split",
        choices=("train", "validation", "test"),
        default="test",
    )
    parser.add_argument("--environment-note", default="")
    parser.add_argument(
        "--lock-v03-camera-controls",
        action=argparse.BooleanOptionalAction,
        default=False,
    )
    parser.add_argument("--target-hue-low", type=int, default=88)
    parser.add_argument("--target-hue-high", type=int, default=118)
    parser.add_argument("--target-sat-min", type=int, default=120)
    parser.add_argument("--target-val-min", type=int, default=100)
    parser.add_argument("--target-min-area", type=float, default=400.0)
    parser.add_argument("--target-max-area", type=float, default=5_000.0)
    parser.add_argument(
        "--min-motion-median-active",
        type=int,
        default=20,
        help="무표적 motion 시퀀스 전체의 최소 중앙 활성 픽셀 수",
    )
    args = parser.parse_args()
    if args.mode == "collect":
        if args.kind is None:
            parser.error("--kind가 필요합니다.")
        if args.sequence_id is None:
            parser.error("--sequence-id가 필요합니다.")
    return args


def main() -> None:
    args = parse_args()
    if args.mode == "self-test":
        run_self_test()
    else:
        collect(args)


if __name__ == "__main__":
    main()
