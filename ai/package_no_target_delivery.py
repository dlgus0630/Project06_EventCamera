#!/usr/bin/env python3
"""Validate and package the original v03 no-target NPZ dataset for A."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT / "ai/no_target_samples_v03"
DEFAULT_MANIFEST = ROOT / "results/no_target_v03_manifest.json"
DEFAULT_ARCHIVE = ROOT / "results/b_to_a_no_target_v03_001.zip"

EXPECTED_SESSIONS = {
    "nt_train_quiet": ("train", 50),
    "nt_train_motion": ("train", 200),
    "nt_validation_quiet": ("validation", 25),
    "nt_validation_motion": ("validation", 75),
    "nt_test_quiet": ("test", 25),
    "nt_test_motion": ("test", 75),
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def scalar(npz: np.lib.npyio.NpzFile, key: str):
    if key not in npz:
        raise ValueError(f"missing NPZ field: {key}")
    value = npz[key]
    if value.shape != ():
        raise ValueError(f"NPZ field {key} must be scalar, got {value.shape}")
    return value.item()


def percentile(values: list[int], q: float) -> float:
    return float(np.percentile(np.asarray(values, dtype=np.float64), q))


def zip_entry(archive: ZipFile, relative_path: str, data: bytes) -> None:
    info = ZipInfo(relative_path, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = ZIP_DEFLATED
    info.external_attr = 0o100644 << 16
    archive.writestr(info, data)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE)
    args = parser.parse_args()

    source = args.source.resolve()
    manifest_path = args.manifest.resolve()
    archive_path = args.archive.resolve()
    npz_paths = sorted(source.glob("sample_*.npz"))
    session_paths = sorted(source.glob("session_*.json"))
    if len(npz_paths) != 450:
        raise ValueError(f"expected 450 NPZ files, got {len(npz_paths)}")
    if len(session_paths) != 6:
        raise ValueError(f"expected 6 session JSON files, got {len(session_paths)}")

    session_values: dict[str, list[int]] = defaultdict(list)
    session_event_values: dict[str, list[int]] = defaultdict(list)
    session_notes: dict[str, set[str]] = defaultdict(set)
    session_timestamps: dict[str, list[str]] = defaultdict(list)
    split_counts: dict[str, int] = defaultdict(int)
    split_active_values: dict[str, list[int]] = defaultdict(list)
    split_event_values: dict[str, list[int]] = defaultdict(list)
    files: list[dict[str, object]] = []

    required_scalars = (
        "noise_threshold",
        "active_pixel_count",
        "sample_index",
        "spec_version",
        "tensor_layout",
        "channel_order",
        "sample_purpose",
        "collection_version",
        "capture_session_id",
        "capture_split",
        "captured_at_utc",
        "camera_device",
        "camera_fps",
        "frame_sequence_index",
        "environment_note",
        "audit_image_relative_path",
    )

    for path in npz_paths:
        data = path.read_bytes()
        with np.load(path, allow_pickle=False) as npz:
            if "input_tensor" not in npz:
                raise ValueError(f"{path}: missing input_tensor")
            tensor = npz["input_tensor"]
            if tensor.shape != (64, 64, 2) or tensor.dtype != np.int8:
                raise ValueError(
                    f"{path}: input_tensor must be int8 HWC (64,64,2), "
                    f"got {tensor.shape} {tensor.dtype}"
                )
            if int(tensor.min()) < 0:
                raise ValueError(f"{path}: polarity event counts must be non-negative")
            for key in required_scalars:
                scalar(npz, key)
            if npz["frame_size_wh"].tolist() != [640, 480]:
                raise ValueError(f"{path}: frame_size_wh must be [640,480]")
            checks = {
                "noise_threshold": 8,
                "spec_version": "common_v1.5",
                "tensor_layout": "HWC_LOGICAL_ONLY",
                "channel_order": "POSITIVE_NEGATIVE",
                "sample_purpose": "NO_TARGET_SCORE_TH",
                "collection_version": "v03_reshoot_1",
                "camera_device": 2,
                "camera_fps": 30.0,
            }
            for key, expected in checks.items():
                actual = scalar(npz, key)
                if actual != expected:
                    raise ValueError(f"{path}: {key}={actual!r}, expected {expected!r}")

            active = int(scalar(npz, "active_pixel_count"))
            recalculated = int(np.count_nonzero(np.any(tensor != 0, axis=2)))
            if active != recalculated:
                raise ValueError(
                    f"{path}: active_pixel_count={active}, recalculated={recalculated}"
                )
            session_id = str(scalar(npz, "capture_session_id"))
            split = str(scalar(npz, "capture_split"))
            if session_id not in EXPECTED_SESSIONS:
                raise ValueError(f"{path}: unexpected session {session_id}")
            expected_split, _ = EXPECTED_SESSIONS[session_id]
            if split != expected_split:
                raise ValueError(
                    f"{path}: split {split} does not match session {expected_split}"
                )
            session_values[session_id].append(active)
            event_count = int(tensor.astype(np.int64).sum())
            session_event_values[session_id].append(event_count)
            session_notes[session_id].add(str(scalar(npz, "environment_note")))
            session_timestamps[session_id].append(str(scalar(npz, "captured_at_utc")))
            split_counts[split] += 1
            split_active_values[split].append(active)
            split_event_values[split].append(event_count)
            files.append(
                {
                    "path": path.relative_to(ROOT).as_posix(),
                    "size_bytes": len(data),
                    "sha256": sha256_bytes(data),
                    "capture_session_id": session_id,
                    "capture_split": split,
                    "active_pixel_count": active,
                    "event_count": event_count,
                }
            )

    for session_id, (split, expected_count) in EXPECTED_SESSIONS.items():
        actual_count = len(session_values[session_id])
        if actual_count != expected_count:
            raise ValueError(
                f"{session_id}: expected {expected_count}, got {actual_count}"
            )

    session_summaries: dict[str, dict[str, object]] = {}
    for session_id, (split, _) in EXPECTED_SESSIONS.items():
        values = session_values[session_id]
        array = np.asarray(values, dtype=np.float64)
        event_values = session_event_values[session_id]
        event_array = np.asarray(event_values, dtype=np.float64)
        session_summaries[session_id] = {
            "capture_split": split,
            "sample_count": len(values),
            "active_pixel_count": {
                "minimum": int(array.min()),
                "mean": float(array.mean()),
                "median": float(np.median(array)),
                "p90": percentile(values, 90),
                "maximum": int(array.max()),
            },
            "event_count": {
                "minimum": int(event_array.min()),
                "mean": float(event_array.mean()),
                "median": float(np.median(event_array)),
                "p90": percentile(event_values, 90),
                "maximum": int(event_array.max()),
            },
            "environment_notes": sorted(session_notes[session_id]),
            "captured_at_utc_first": min(session_timestamps[session_id]),
            "captured_at_utc_last": max(session_timestamps[session_id]),
        }

    dataset_digest = hashlib.sha256()
    for entry in files:
        dataset_digest.update(str(entry["path"]).encode("utf-8"))
        dataset_digest.update(b"\0")
        dataset_digest.update(str(entry["sha256"]).encode("ascii"))
        dataset_digest.update(b"\n")

    split_summaries: dict[str, dict[str, object]] = {}
    for split in ("train", "validation", "test"):
        active_values = split_active_values[split]
        event_values = split_event_values[split]
        split_summaries[split] = {
            "sample_count": len(active_values),
            "active_pixel_count": {
                "mean": float(np.mean(active_values)),
                "median": float(np.median(active_values)),
                "p90": percentile(active_values, 90),
            },
            "event_count": {
                "mean": float(np.mean(event_values)),
                "median": float(np.median(event_values)),
                "p90": percentile(event_values, 90),
            },
        }

    session_metadata_files = []
    for path in session_paths:
        data = path.read_bytes()
        session_metadata_files.append(
            {
                "path": path.relative_to(ROOT).as_posix(),
                "size_bytes": len(data),
                "sha256": sha256_bytes(data),
            }
        )

    manifest = {
        "document_id": "B_TO_A_NO_TARGET_V03_MANIFEST_001",
        "base_spec_version": "common_v1.5",
        "model_version": "model_v03",
        "dataset_version": "v03_reshoot_1",
        "purpose": "A independent INT8 score reproduction and temporal-filter analysis",
        "source_directory": "ai/no_target_samples_v03",
        "tensor_contract": {
            "storage_shape": [64, 64, 2],
            "storage_layout": "HWC_LOGICAL_ONLY",
            "channel_order": "POSITIVE_NEGATIVE",
            "dtype": "int8",
            "consumer_conversion": "transpose HWC to CHW before NPU inference",
            "frame_size_wh": [640, 480],
            "event_noise_threshold": 8,
        },
        "sample_count": len(files),
        "split_counts": dict(sorted(split_counts.items())),
        "session_count": len(EXPECTED_SESSIONS),
        "session_summaries": session_summaries,
        "split_summaries": split_summaries,
        "dataset_content_sha256": dataset_digest.hexdigest(),
        "audit_images_included": False,
        "session_metadata_file_count": len(session_paths),
        "session_metadata_files": session_metadata_files,
        "validation": {
            "npz_format_errors": 0,
            "active_pixel_count_mismatches": 0,
            "session_or_split_mismatches": 0,
        },
        "files": files,
    }
    manifest_data = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode(
        "utf-8"
    )
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_bytes(manifest_data)

    archive_path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(archive_path, "w") as archive:
        for path in npz_paths + session_paths:
            zip_entry(archive, path.relative_to(ROOT).as_posix(), path.read_bytes())
        zip_entry(
            archive,
            manifest_path.relative_to(ROOT).as_posix(),
            manifest_data,
        )

    expected_archive_data = {
        path.relative_to(ROOT).as_posix(): path.read_bytes()
        for path in npz_paths + session_paths
    }
    expected_archive_data[manifest_path.relative_to(ROOT).as_posix()] = manifest_data
    with ZipFile(archive_path, "r") as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError("ZIP contains duplicate entry names")
        if set(names) != set(expected_archive_data):
            missing = sorted(set(expected_archive_data) - set(names))
            extra = sorted(set(names) - set(expected_archive_data))
            raise ValueError(f"ZIP entry mismatch: missing={missing}, extra={extra}")
        if archive.testzip() is not None:
            raise ValueError("ZIP CRC verification failed")
        for name, expected_data in expected_archive_data.items():
            if archive.read(name) != expected_data:
                raise ValueError(f"ZIP entry differs from source bytes: {name}")

    archive_data = archive_path.read_bytes()
    print(f"[PASS] NPZ validation: {len(npz_paths)} files")
    print(f"[PASS] Session JSON: {len(session_paths)} files")
    print(f"[PASS] Split counts: {dict(sorted(split_counts.items()))}")
    print(f"[PASS] Manifest: {manifest_path.relative_to(ROOT)}")
    print(f"[PASS] ZIP entries: {len(npz_paths) + len(session_paths) + 1}")
    print("[PASS] ZIP source-byte / CRC verification")
    print(f"[PASS] ZIP: {archive_path.relative_to(ROOT)}")
    print(f"SHA256 {sha256_bytes(archive_data)}")


if __name__ == "__main__":
    main()
