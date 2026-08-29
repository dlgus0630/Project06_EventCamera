#!/usr/bin/env python3
"""Offline V06 builder: raw color frames -> event NPZ plus full diagnostics."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

from color_presence_gate import ColorGateConfig, detect_target_presence_detailed
from dataset import (
    LABEL_SOURCE_TARGET_MARKER,
    V06_COLLECTION_VERSION,
    CaptureMetadata,
    build_audit_image,
    build_event_tensor,
    build_one_hot_heatmap,
    frame_to_gray64,
    map_source_to_label,
    measure_event_label_alignment,
    motion_speed_bin,
    positive_argmax_distance,
    save_dataset_sample,
    save_no_target_sample,
    validate_dataset_sample,
    validate_no_target_sample,
)


DEFAULT_OUTPUT_ROOT = Path("ai/v06_dataset_private")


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


def append_npz_fields(path: Path, fields: dict[str, np.ndarray]) -> None:
    """Atomically append V06 provenance while retaining the frozen NPZ fields."""
    with np.load(path, allow_pickle=False) as stored:
        overlap = set(stored.files) & set(fields)
        if overlap:
            raise ValueError(f"NPZ 추가 field가 기존 field와 겹칩니다: {sorted(overlap)}")
        payload = {name: stored[name] for name in stored.files}
    payload.update(fields)
    temporary = path.with_name(f".{path.name}.tmp")
    with temporary.open("wb") as stream:
        np.savez_compressed(stream, **payload)
    temporary.replace(path)


def safe_frame_path(session_directory: Path, relative_text: str) -> Path:
    relative = Path(relative_text)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(f"안전하지 않은 원본 Frame 경로: {relative_text}")
    path = session_directory / relative
    if not path.is_file():
        raise FileNotFoundError(f"원본 Frame 누락: {path}")
    return path


def load_raw_session(session_directory: Path) -> tuple[dict[str, object], list[dict[str, object]]]:
    session = json.loads((session_directory / "session.json").read_text(encoding="utf-8"))
    frames = json.loads((session_directory / "frames.json").read_text(encoding="utf-8"))
    if session.get("collection_version") != V06_COLLECTION_VERSION:
        raise ValueError("V06 원본 보존 Session이 아닙니다.")
    if not isinstance(frames, list) or len(frames) < 2:
        raise ValueError("원본 Session에는 최소 2개 Frame이 필요합니다.")
    if int(session.get("stored_frame_count", -1)) != len(frames):
        raise ValueError("session.json의 stored_frame_count가 frames.json과 다릅니다.")
    expected_indices = list(range(len(frames)))
    actual_indices = [int(record["current_frame_index"]) for record in frames]
    if actual_indices != expected_indices:
        raise ValueError("원본 Frame index가 연속적이지 않습니다.")
    previous_monotonic = -1
    for record in frames:
        frame_path = safe_frame_path(session_directory, str(record["frame_relative_path"]))
        if sha256_file(frame_path) != record["frame_sha256"]:
            raise ValueError(f"원본 Frame SHA-256 불일치: {frame_path}")
        monotonic_ns = int(record["monotonic_ns"])
        if monotonic_ns <= previous_monotonic:
            raise ValueError("원본 Frame timestamp가 역전되거나 중복됐습니다.")
        previous_monotonic = monotonic_ns
    return session, frames


def extra_fields(
    *,
    session: dict[str, object],
    previous_index: int,
    current_index: int,
    target_present: int,
    detail,
    active_pixel_count: int,
    target_positive_pixels: int,
    target_event_pixels: int,
    target_event_ratio: float,
    argmax_x: int,
    argmax_y: int,
    argmax_distance: int,
    speed_bin: str,
    raw_frame_path: str,
    raw_frame_sha256: str,
) -> dict[str, np.ndarray]:
    return {
        "previous_frame_index": np.array(previous_index, dtype=np.int32),
        "current_frame_index": np.array(current_index, dtype=np.int32),
        "camera_motion": np.array(str(session["camera_motion"])),
        "target_present_ground_truth": np.array(target_present, dtype=np.int8),
        "target_positive_pixels": np.array(target_positive_pixels, dtype=np.int32),
        "color_blob_area": np.array(float(detail.area), dtype=np.float32),
        "color_gate_raw_score": np.array(float(detail.area), dtype=np.float32),
        "color_gate_confidence": np.array(float(detail.confidence), dtype=np.float32),
        "color_gate_present": np.array(int(detail.present), dtype=np.int8),
        "color_blob_touches_edge": np.array(int(detail.touches_edge), dtype=np.int8),
        "v06_active_pixel_count": np.array(active_pixel_count, dtype=np.int32),
        "v06_target_event_pixels": np.array(target_event_pixels, dtype=np.int32),
        "v06_target_event_ratio": np.array(target_event_ratio, dtype=np.float32),
        "v06_positive_argmax_cell": np.array([argmax_x, argmax_y], dtype=np.int16),
        "v06_positive_argmax_distance": np.array(argmax_distance, dtype=np.int16),
        "v06_motion_speed_bin": np.array(speed_bin),
        "raw_current_frame_relative_path": np.array(raw_frame_path),
        "raw_current_frame_sha256": np.array(raw_frame_sha256),
    }


def build_session(
    session_directory: Path,
    output_root: Path = DEFAULT_OUTPUT_ROOT,
    noise_threshold: int = 8,
    allow_test_build: bool = False,
) -> dict[str, object]:
    session_directory = session_directory.resolve()
    session, frames = load_raw_session(session_directory)
    capture_split = str(session["capture_split"])
    if capture_split == "test" and not allow_test_build:
        raise RuntimeError(
            "외부/Test Session Builder는 잠겨 있습니다. Validation Lock과 A 확인 전에는 "
            "--allow-test-build를 사용하지 마세요."
        )
    session_id = str(session["session_id"])
    output_directory = output_root.resolve() / session_id
    if output_directory.exists():
        raise FileExistsError(f"기존 Dataset Session을 덮어쓸 수 없습니다: {output_directory}")
    output_directory.mkdir(parents=True)

    color_config = ColorGateConfig(**session["color_gate_candidate"])
    target_present = int(session["target_present_ground_truth"])
    camera = session["camera"]
    records: list[dict[str, object]] = []
    output_paths: list[Path] = []
    previous_label = None
    sample_index = 1
    for current_index in range(1, len(frames)):
        previous_index = current_index - 1
        previous_record = frames[previous_index]
        current_record = frames[current_index]
        previous_path = safe_frame_path(
            session_directory, str(previous_record["frame_relative_path"])
        )
        current_path = safe_frame_path(
            session_directory, str(current_record["frame_relative_path"])
        )
        previous_frame = cv2.imread(str(previous_path), cv2.IMREAD_COLOR)
        current_frame = cv2.imread(str(current_path), cv2.IMREAD_COLOR)
        reasons: list[str] = []
        if previous_frame is None or current_frame is None:
            reasons.append("FRAME_DECODE_FAILURE")
            records.append(
                {
                    "previous_frame_index": previous_index,
                    "current_frame_index": current_index,
                    "eligible": False,
                    "exclusion_reasons": reasons,
                }
            )
            continue
        if previous_frame.shape != current_frame.shape or current_frame.ndim != 3:
            reasons.append("FRAME_SHAPE_OR_FORMAT_ERROR")
            records.append(
                {
                    "previous_frame_index": previous_index,
                    "current_frame_index": current_index,
                    "eligible": False,
                    "exclusion_reasons": reasons,
                }
            )
            continue

        detail, mask = detect_target_presence_detailed(current_frame, color_config)
        tensor = build_event_tensor(
            frame_to_gray64(previous_frame),
            frame_to_gray64(current_frame),
            noise_threshold=noise_threshold,
        )
        active_pixel_count = int(np.count_nonzero(tensor))
        target_positive_pixels = 0
        target_event_pixels = 0
        target_event_ratio = 0.0
        argmax_x = -1
        argmax_y = -1
        argmax_distance = -1
        speed_value = 0.0
        speed_bin = str(session["motion_speed_bin"])
        label = None
        alignment = None
        if target_present:
            if not detail.present or detail.center_x is None or detail.center_y is None:
                reasons.append("TARGET_MARKER_LABEL_DETECTION_FAILURE")
                previous_label = None
            else:
                height, width = current_frame.shape[:2]
                label = map_source_to_label(detail.center_x, detail.center_y, width, height)
                alignment = measure_event_label_alignment(
                    tensor, label.heatmap_x, label.heatmap_y
                )
                target_positive_pixels = alignment.target_positive_pixel_count
                target_event_pixels = alignment.target_event_pixel_count
                target_event_ratio = (
                    float(target_event_pixels) / active_pixel_count
                    if active_pixel_count
                    else 0.0
                )
                argmax_x = alignment.positive_energy_argmax_x
                argmax_y = alignment.positive_energy_argmax_y
                argmax_distance = positive_argmax_distance(
                    alignment, label.heatmap_x, label.heatmap_y
                )
                if previous_label is not None:
                    speed_value = float(
                        max(
                            abs(label.tensor_x - previous_label.tensor_x),
                            abs(label.tensor_y - previous_label.tensor_y),
                        )
                    )
                    speed_bin = motion_speed_bin(speed_value)
                previous_label = label
                if active_pixel_count == 0 or target_event_pixels == 0:
                    reasons.append("TARGET_EVENT_UNOBSERVABLE")

        eligible = not reasons
        record = {
            "capture_session_id": session_id,
            "capture_split": capture_split,
            "frame_sequence_index": current_index,
            "previous_frame_index": previous_index,
            "current_frame_index": current_index,
            "camera_fps": float(camera["fps"]),
            "camera_motion": session["camera_motion"],
            "motion_speed_bin": speed_bin,
            "target_present_ground_truth": target_present,
            "label_source": "TARGET_MARKER" if target_present else "NO_TARGET",
            "source_xy": (
                [detail.center_x, detail.center_y] if detail.present else None
            ),
            "heatmap_xy": (
                [label.heatmap_x, label.heatmap_y] if label is not None else None
            ),
            "active_pixel_count": active_pixel_count,
            "target_positive_pixels": target_positive_pixels if target_present else None,
            "target_event_pixels": target_event_pixels if target_present else None,
            "target_event_ratio": target_event_ratio if target_present else None,
            "positive_argmax_cell": (
                [argmax_x, argmax_y] if target_present and alignment is not None else None
            ),
            "positive_argmax_distance": (
                argmax_distance if target_present and alignment is not None else None
            ),
            "color_blob_area": detail.area,
            "color_gate_raw_score": detail.area,
            "color_gate_present": detail.present,
            "eligible": eligible,
            "exclusion_reasons": reasons,
            "raw_current_frame_relative_path": current_record["frame_relative_path"],
            "raw_current_frame_sha256": current_record["frame_sha256"],
        }
        if eligible:
            metadata = CaptureMetadata(
                session_id=session_id,
                split=capture_split,
                frame_sequence_index=current_index,
                camera_device=int(camera["device"]),
                camera_fps=float(camera["fps"]),
                environment_note=str(session["environment_note"]),
                captured_at_utc=str(current_record["captured_at_utc"]),
                collection_version=V06_COLLECTION_VERSION,
            )
            audit = build_audit_image(current_frame, mask)
            if target_present:
                assert label is not None and alignment is not None
                output_path = save_dataset_sample(
                    output_directory=output_directory,
                    sample_index=sample_index,
                    input_tensor=tensor,
                    label_heatmap=build_one_hot_heatmap(label),
                    label=label,
                    frame_width=current_frame.shape[1],
                    frame_height=current_frame.shape[0],
                    noise_threshold=noise_threshold,
                    label_source=LABEL_SOURCE_TARGET_MARKER,
                    capture_metadata=metadata,
                    audit_image=audit,
                    target_marker_area=detail.area,
                    training_gate_metadata={
                        "gate_profile": "v06_diagnostic",
                        "positive_argmax_cell_x": argmax_x,
                        "positive_argmax_cell_y": argmax_y,
                        "positive_argmax_distance": argmax_distance,
                        "target_event_pixels": target_event_pixels,
                        "target_event_ratio": target_event_ratio,
                        "motion_speed_bin": speed_bin,
                        "motion_speed_px_per_frame": speed_value,
                    },
                )
                validate_dataset_sample(output_path)
            else:
                output_path = save_no_target_sample(
                    output_directory=output_directory,
                    sample_index=sample_index,
                    input_tensor=tensor,
                    frame_width=current_frame.shape[1],
                    frame_height=current_frame.shape[0],
                    noise_threshold=noise_threshold,
                    capture_metadata=metadata,
                    audit_image=audit,
                )
                validate_no_target_sample(output_path)
            append_npz_fields(
                output_path,
                extra_fields(
                    session=session,
                    previous_index=previous_index,
                    current_index=current_index,
                    target_present=target_present,
                    detail=detail,
                    active_pixel_count=active_pixel_count,
                    target_positive_pixels=target_positive_pixels,
                    target_event_pixels=target_event_pixels,
                    target_event_ratio=target_event_ratio,
                    argmax_x=argmax_x,
                    argmax_y=argmax_y,
                    argmax_distance=argmax_distance,
                    speed_bin=speed_bin,
                    raw_frame_path=str(current_record["frame_relative_path"]),
                    raw_frame_sha256=str(current_record["frame_sha256"]),
                ),
            )
            output_paths.append(output_path)
            record["dataset_relative_path"] = output_path.name
            sample_index += 1
        records.append(record)

    distance_counts = Counter(
        "d>=3" if int(record["positive_argmax_distance"]) >= 3 else f"d={record['positive_argmax_distance']}"
        for record in records
        if record["positive_argmax_distance"] is not None
    )
    speed_counts = Counter(str(record["motion_speed_bin"]) for record in records)
    exclusion_counts = Counter(
        reason for record in records for reason in record["exclusion_reasons"]
    )
    write_json_atomic(output_directory / "frame_quality.json", records)
    manifest = {
        "collection_version": V06_COLLECTION_VERSION,
        "session_id": session_id,
        "capture_split": capture_split,
        "raw_session_path": str(session_directory),
        "raw_frame_count": len(frames),
        "pair_count": len(records),
        "saved_sample_count": len(output_paths),
        "excluded_pair_count": len(records) - len(output_paths),
        "argmax_used_as_storage_gate": False,
        "distance_distribution": dict(sorted(distance_counts.items())),
        "motion_speed_distribution": dict(sorted(speed_counts.items())),
        "exclusion_reason_counts": dict(sorted(exclusion_counts.items())),
        "external_test_used": False,
        "samples": [
            {"path": path.name, "sha256": sha256_file(path)} for path in output_paths
        ],
    }
    write_json_atomic(output_directory / "dataset_manifest.json", manifest)
    return manifest


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="V06 원본 Session Offline Builder")
    parser.add_argument("session_directory", type=Path)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    parser.add_argument("--noise-threshold", type=int, default=8)
    parser.add_argument("--allow-test-build", action="store_true")
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    result = build_session(
        arguments.session_directory,
        output_root=arguments.output_root,
        noise_threshold=arguments.noise_threshold,
        allow_test_build=arguments.allow_test_build,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
