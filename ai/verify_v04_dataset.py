#!/usr/bin/env python3
"""Verify v04 capture counts, quality, leakage and file-level provenance."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np

from dataset import (
    LABEL_SOURCE_TARGET_MARKER,
    REJECTED_LABEL_SOURCES,
    V04_COLLECTION_VERSION,
    build_quality_distribution,
    inspect_dataset_directory,
    inspect_no_target_directory,
)
from v04_retrain_contract import (
    ALL_SESSIONS,
    NO_TARGET_DIRECTORY,
    NO_TARGET_SESSIONS,
    TARGET_DIRECTORY,
    TARGET_SESSIONS,
    assert_external_sessions_absent,
    sha256_file,
    verify_external_lock,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "results/model_v04_dataset_manifest.json"


def file_record(path: Path) -> dict[str, object]:
    return {
        "path": path.relative_to(ROOT).as_posix(),
        "size_bytes": path.stat().st_size,
        "sha256": sha256_file(path),
    }


def verify_complete_dataset() -> dict[str, object]:
    verify_external_lock()
    target_paths, targets, target_errors, _ = inspect_dataset_directory(
        TARGET_DIRECTORY
    )
    no_target_paths, no_targets, no_target_errors = inspect_no_target_directory(
        NO_TARGET_DIRECTORY
    )
    errors = target_errors + no_target_errors
    if errors:
        path, message = errors[0]
        raise RuntimeError(f"v04 Dataset 형식 오류: {path}: {message}")
    assert_external_sessions_absent([*targets, *no_targets])
    expected_ids = {spec.session_id for spec in ALL_SESSIONS}
    actual_ids = {
        sample.capture_session_id for sample in [*targets, *no_targets]
    }
    unexpected = sorted(actual_ids - expected_ids)
    if unexpected:
        raise RuntimeError(f"정의되지 않은 v04 Session: {', '.join(unexpected)}")
    wrong_version = [
        sample.path
        for sample in [*targets, *no_targets]
        if sample.collection_version != V04_COLLECTION_VERSION
    ]
    if wrong_version:
        raise RuntimeError(
            f"v04 collection_version 불일치: {wrong_version[0]}"
        )

    accepted_targets, rejected_targets, _ = build_quality_distribution(
        targets,
        minimum_active_pixels=8,
        maximum_active_pixels=1200,
        minimum_target_positive_pixels=4,
        require_target_positive_argmax=True,
        minimum_target_event_pixels=8,
        minimum_target_event_ratio=0.10,
    )
    if rejected_targets:
        raise RuntimeError(
            "새 target Dataset은 strict 품질 Gate를 전량 통과해야 합니다: "
            f"{rejected_targets[0].path}"
        )
    target_by_session = {
        spec.session_id: [
            sample
            for sample in accepted_targets
            if sample.capture_session_id == spec.session_id
        ]
        for spec in TARGET_SESSIONS
    }
    no_target_by_session = {
        spec.session_id: [
            sample
            for sample in no_targets
            if sample.capture_session_id == spec.session_id
        ]
        for spec in NO_TARGET_SESSIONS
    }

    session_summaries: dict[str, object] = {}
    for spec in TARGET_SESSIONS:
        samples = target_by_session[spec.session_id]
        if len(samples) < spec.minimum_samples:
            raise RuntimeError(
                f"{spec.session_id}: target Sample 부족 "
                f"{len(samples)}/{spec.minimum_samples}"
            )
        distribution = np.zeros((8, 8), dtype=np.int32)
        for sample in samples:
            distribution[sample.heatmap_y, sample.heatmap_x] += 1
        minimum = int(distribution.min())
        if minimum < spec.minimum_per_cell:
            y, x = (int(v) for v in np.argwhere(distribution < spec.minimum_per_cell)[0])
            raise RuntimeError(
                f"{spec.session_id}: Cell ({x},{y}) 부족 "
                f"{int(distribution[y,x])}/{spec.minimum_per_cell}"
            )
        session_summaries[spec.session_id] = {
            "kind": spec.kind,
            "split": spec.split,
            "sample_count": len(samples),
            "minimum_per_cell": minimum,
            "condition": spec.condition,
        }

    quiet_count = 0
    for spec in NO_TARGET_SESSIONS:
        samples = no_target_by_session[spec.session_id]
        if len(samples) < spec.minimum_samples:
            raise RuntimeError(
                f"{spec.session_id}: no-target Sample 부족 "
                f"{len(samples)}/{spec.minimum_samples}"
            )
        session_quiet = sum(sample.active_pixel_count == 0 for sample in samples)
        quiet_count += session_quiet
        if session_quiet / len(samples) > 0.20:
            raise RuntimeError(
                f"{spec.session_id}: quiet 비율이 20%를 넘습니다."
            )
        session_summaries[spec.session_id] = {
            "kind": spec.kind,
            "split": spec.split,
            "sample_count": len(samples),
            "quiet_count": session_quiet,
            "condition": spec.condition,
        }

    all_no_target_count = len(no_targets)
    if quiet_count / max(1, all_no_target_count) > 0.20:
        raise RuntimeError("전체 no-target quiet 비율이 20%를 넘습니다.")

    session_roles: dict[str, str] = {}
    for sample in [*targets, *no_targets]:
        prior = session_roles.setdefault(
            sample.capture_session_id, sample.capture_split
        )
        if prior != sample.capture_split:
            raise RuntimeError(
                f"Session Split 누수: {sample.capture_session_id}"
            )

    files: list[dict[str, object]] = []
    for path in sorted([*target_paths, *no_target_paths]):
        record = file_record(path)
        with np.load(path, allow_pickle=False) as payload:
            record.update(
                {
                    "capture_session_id": str(
                        payload["capture_session_id"].item()
                    ),
                    "capture_split": str(payload["capture_split"].item()),
                    "collection_version": str(
                        payload["collection_version"].item()
                    ),
                }
            )
            if "label_source" in payload.files:
                label_source = str(payload["label_source"].item())
                if label_source in REJECTED_LABEL_SOURCES:
                    raise RuntimeError(f"Laser Label 발견: {path}")
                if label_source != LABEL_SOURCE_TARGET_MARKER:
                    raise RuntimeError(f"잘못된 target Label 출처: {path}")
                record["label_source"] = label_source
        files.append(record)
    auxiliary_paths = sorted(TARGET_DIRECTORY.glob("session_*.json"))
    auxiliary_paths += sorted(NO_TARGET_DIRECTORY.glob("session_*.json"))
    auxiliary_paths += sorted((TARGET_DIRECTORY / "audit").glob("*.jpg"))
    auxiliary_paths += sorted((NO_TARGET_DIRECTORY / "audit").glob("*.jpg"))
    auxiliary_files = [file_record(path) for path in auxiliary_paths]

    split_counts = Counter(sample.capture_split for sample in targets)
    no_target_split_counts = Counter(
        sample.capture_split for sample in no_targets
    )
    return {
        "document_id": "MODEL_V04_DATASET_MANIFEST_001",
        "request_document": "A_TO_B_V05_RETRAIN_REQUEST_001",
        "model_version": "model_v04",
        "collection_version": V04_COLLECTION_VERSION,
        "training_allowed": True,
        "v04_external_test_training_use_count": 0,
        "laser_label_count": 0,
        "target_directory": TARGET_DIRECTORY.relative_to(ROOT).as_posix(),
        "no_target_directory": NO_TARGET_DIRECTORY.relative_to(ROOT).as_posix(),
        "target_split_counts": dict(sorted(split_counts.items())),
        "no_target_split_counts": dict(sorted(no_target_split_counts.items())),
        "target_sample_count": len(targets),
        "no_target_sample_count": len(no_targets),
        "quiet_no_target_count": quiet_count,
        "session_leak_count": 0,
        "session_summaries": session_summaries,
        "files": files,
        "auxiliary_files": auxiliary_files,
        "validation": {
            "format_errors": 0,
            "strict_target_quality_rejections": 0,
            "external_test_leaks": 0,
            "laser_labels": 0,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="model_v04 Dataset 검증기")
    parser.add_argument(
        "--mode", choices=("preflight", "dataset-check"), default="preflight"
    )
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    args = parser.parse_args()
    lock = verify_external_lock()
    print(
        "[PASS] V04 external Test locked: "
        f"training_allowed={lock['training_allowed']} / "
        f"samples={lock['sample_count']}"
    )
    if args.mode == "preflight":
        print(f"[READY] target capture directory: {TARGET_DIRECTORY}")
        print(f"[READY] no-target capture directory: {NO_TARGET_DIRECTORY}")
        print(f"[READY] fixed capture sessions: {len(ALL_SESSIONS)}")
        return
    manifest = verify_complete_dataset()
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.manifest.with_suffix(args.manifest.suffix + ".tmp")
    temporary.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(args.manifest)
    print(
        f"[PASS] target/no-target: {manifest['target_sample_count']}/"
        f"{manifest['no_target_sample_count']}"
    )
    print("[PASS] Session leak=0 / external use=0 / laser label=0")
    print(f"[PASS] Manifest: {args.manifest}")


if __name__ == "__main__":
    main()
