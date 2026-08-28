#!/usr/bin/env python3
"""Verify V05 relaxed-d1 samples, balance, speed bins and provenance."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np

from dataset import (
    LABEL_SOURCE_TARGET_MARKER,
    V04_COLLECTION_VERSION,
    inspect_dataset_directory,
)
from v04_retrain_contract import (
    EXISTING_TARGET_DIRECTORY,
    RELAXED_D1_SESSION,
    RELAXED_D1_TARGET_DIRECTORY,
    ROOT,
    TARGET_DIRECTORY,
    assert_external_sessions_absent,
    sha256_file,
    verify_external_lock,
)


DEFAULT_MANIFEST = ROOT / "results/model_v04_relaxed_d1_dataset_manifest.json"


def file_record(path: Path) -> dict[str, object]:
    return {
        "path": path.relative_to(ROOT).as_posix(),
        "size_bytes": path.stat().st_size,
        "sha256": sha256_file(path),
    }


def strict_train_count() -> int:
    count = 0
    for directory in (EXISTING_TARGET_DIRECTORY, TARGET_DIRECTORY):
        _, samples, errors, _ = inspect_dataset_directory(directory)
        if errors:
            path, message = errors[0]
            raise RuntimeError(f"strict Dataset 형식 오류: {path}: {message}")
        count += sum(
            sample.capture_split == "train"
            and sample.positive_argmax_distance == 0
            and 8 <= sample.active_pixel_count <= 1200
            and sample.target_positive_pixel_count >= 4
            and sample.target_event_pixel_count >= 8
            and sample.target_event_ratio >= 0.10
            for sample in samples
        )
    return count


def verify_dataset(require_complete: bool) -> dict[str, object]:
    lock = verify_external_lock()
    if int(lock["sample_count"]) != 540:
        raise RuntimeError("잠긴 외부 Test 수가 540개가 아닙니다.")
    paths, samples, errors, _ = inspect_dataset_directory(
        RELAXED_D1_TARGET_DIRECTORY
    )
    if errors:
        path, message = errors[0]
        raise RuntimeError(f"relaxed-d1 Dataset 형식 오류: {path}: {message}")
    assert_external_sessions_absent(samples)

    for sample in samples:
        if sample.capture_session_id != RELAXED_D1_SESSION.session_id:
            raise RuntimeError(f"relaxed-d1 Session 불일치: {sample.path}")
        if sample.capture_split != "train":
            raise RuntimeError(f"relaxed-d1은 Train-only여야 합니다: {sample.path}")
        if sample.collection_version != V04_COLLECTION_VERSION:
            raise RuntimeError(f"collection_version 불일치: {sample.path}")
        if sample.gate_profile != "relaxed_d1":
            raise RuntimeError(f"gate_profile 불일치: {sample.path}")
        if sample.positive_argmax_distance != 1:
            raise RuntimeError(f"d=1이 아닌 relaxed Sample: {sample.path}")
        if not 8 <= sample.active_pixel_count <= 1200:
            raise RuntimeError(f"active pixel Gate 불통과: {sample.path}")
        if sample.target_positive_pixel_count < 4:
            raise RuntimeError(f"target positive Gate 불통과: {sample.path}")
        if sample.target_event_pixel_count < 8:
            raise RuntimeError(f"target event Gate 불통과: {sample.path}")
        if sample.target_event_ratio < 0.10:
            raise RuntimeError(f"target event ratio Gate 불통과: {sample.path}")
        with np.load(sample.path, allow_pickle=False) as payload:
            if str(payload["label_source"].item()) != LABEL_SOURCE_TARGET_MARKER:
                raise RuntimeError(f"label_source 불일치: {sample.path}")

    distribution = np.zeros((8, 8), dtype=np.int32)
    for sample in samples:
        distribution[sample.heatmap_y, sample.heatmap_x] += 1
    speed_counts = Counter(sample.motion_speed_bin for sample in samples)
    strict_count = strict_train_count()
    if len(samples) > strict_count:
        raise RuntimeError(
            "relaxed-d1 수가 strict Train target 수보다 많습니다: "
            f"{len(samples)}/{strict_count}"
        )
    missing_speed_bins = [
        speed for speed in ("slow", "medium", "fast") if speed_counts[speed] == 0
    ]
    if require_complete:
        if len(samples) < RELAXED_D1_SESSION.minimum_samples:
            raise RuntimeError(
                f"relaxed-d1 Sample 부족: {len(samples)}/"
                f"{RELAXED_D1_SESSION.minimum_samples}"
            )
        if int(distribution.min()) < RELAXED_D1_SESSION.minimum_per_cell:
            y, x = (
                int(value)
                for value in np.argwhere(
                    distribution < RELAXED_D1_SESSION.minimum_per_cell
                )[0]
            )
            raise RuntimeError(
                f"Cell ({x},{y}) 부족: {int(distribution[y, x])}/"
                f"{RELAXED_D1_SESSION.minimum_per_cell}"
            )
        if missing_speed_bins:
            raise RuntimeError(
                "속도 구간 Sample이 비었습니다: " + ", ".join(missing_speed_bins)
            )

    auxiliary_paths = sorted(
        RELAXED_D1_TARGET_DIRECTORY.glob("session_*.json")
    )
    auxiliary_paths += sorted(
        RELAXED_D1_TARGET_DIRECTORY.glob("capture_summary_*.json")
    )
    auxiliary_paths += sorted(
        (RELAXED_D1_TARGET_DIRECTORY / "audit").glob("*.jpg")
    )
    manifest = {
        "document_id": "MODEL_V04_RELAXED_D1_DATASET_MANIFEST_001",
        "approval_document": "A_TO_B_V05_TRAINING_GATE_APPROVAL_001",
        "model_version": "model_v04",
        "collection_version": V04_COLLECTION_VERSION,
        "gate_profile": "relaxed_d1",
        "distance_metric": "chebyshev_cell_distance",
        "distance_distribution_saved": {
            "d0": 0,
            "d1": len(samples),
            "d_ge_2": 0,
        },
        "sample_count": len(samples),
        "strict_train_target_count": strict_count,
        "relaxed_per_epoch_cap": strict_count,
        "relaxed_count_within_cap": len(samples) <= strict_count,
        "minimum_per_cell": int(distribution.min()) if samples else 0,
        "cell_distribution_yx": distribution.tolist(),
        "speed_bin_rule": {
            "coordinate_space": "64x64_tensor_pixels_per_adjacent_frame",
            "slow": "speed <= 1",
            "medium": "1 < speed <= 4",
            "fast": "speed > 4",
        },
        "speed_distribution": {
            speed: speed_counts[speed] for speed in ("slow", "medium", "fast")
        },
        "quality_gate": {
            "minimum_active_pixels": 8,
            "maximum_active_pixels": 1200,
            "minimum_target_positive_pixels": 4,
            "minimum_target_event_pixels": 8,
            "minimum_target_event_ratio": 0.10,
            "positive_argmax_distance": 1,
        },
        "historical_17616_reinspection": {
            "requested_frame_count": 17616,
            "persisted_raw_frame_count": 0,
            "status": "NOT_REINSPECTABLE",
            "reason": (
                "the prior collector persisted accepted NPZ/audit samples only; "
                "raw rejected camera frames were not recorded"
            ),
        },
        "external_test_540": {
            "sample_count": 540,
            "executed": False,
            "training_use_count": 0,
            "validation_use_count": 0,
            "calibration_use_count": 0,
        },
        "complete": (
            len(samples) >= RELAXED_D1_SESSION.minimum_samples
            and int(distribution.min()) >= RELAXED_D1_SESSION.minimum_per_cell
            and not missing_speed_bins
        ),
        "files": [file_record(path) for path in sorted(paths)],
        "auxiliary_files": [file_record(path) for path in auxiliary_paths],
    }
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="relaxed-d1 Dataset 검증기")
    parser.add_argument("--allow-incomplete", action="store_true")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    args = parser.parse_args()
    manifest = verify_dataset(require_complete=not args.allow_incomplete)
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.manifest.with_suffix(args.manifest.suffix + ".tmp")
    temporary.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(args.manifest)
    print(
        f"[{'PASS' if manifest['complete'] else 'INCOMPLETE'}] relaxed-d1="
        f"{manifest['sample_count']} / min-per-cell="
        f"{manifest['minimum_per_cell']} / speed="
        f"{manifest['speed_distribution']}"
    )
    print("[LOCKED] external Test 540 executed=0, use=0")
    print(f"[MANIFEST] {args.manifest}")


if __name__ == "__main__":
    main()
