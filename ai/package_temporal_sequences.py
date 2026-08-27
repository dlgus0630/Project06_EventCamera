#!/usr/bin/env python3
"""Verify and privately package contiguous v03 sequences requested by A."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np

from collect_temporal_sequences import verify_sequence_directory


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT / "ai/temporal_sequences_v03_private"
DEFAULT_MANIFEST = ROOT / "results/temporal_sequences_v03_manifest.json"
DEFAULT_NO_TARGET_MANIFEST = ROOT / "results/no_target_seq_v03_manifest.json"
DEFAULT_TARGET_MANIFEST = ROOT / "results/target_seq_v03_manifest.json"
DEFAULT_ARCHIVE = ROOT / "results/b_to_a_temporal_sequences_v03_001.zip"
APPROVAL_DOCUMENT = ROOT / "handoff/B_TO_A_FREEZE_APPROVAL_001.md"
RESPONSE_DOCUMENT = ROOT / "handoff/B_TO_A_V04_RESPONSE_001.md"
PACKAGE_ROOT = "b_to_a_temporal_sequences_v03_001"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def scalar(sample: np.lib.npyio.NpzFile, name: str):
    if name not in sample.files or sample[name].shape != ():
        raise ValueError(f"NPZ scalar field 누락/형식 오류: {name}")
    return sample[name].item()


def zip_entry(archive: ZipFile, path: str, data: bytes) -> None:
    info = ZipInfo(path, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = ZIP_DEFLATED
    info.external_attr = 0o100644 << 16
    archive.writestr(info, data)


def numerical_summary(values: list[int]) -> dict[str, float | int]:
    array = np.asarray(values, dtype=np.float64)
    return {
        "minimum": int(array.min()),
        "mean": float(array.mean()),
        "median": float(np.median(array)),
        "p90": float(np.percentile(array, 90)),
        "maximum": int(array.max()),
    }


def display_path(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def dataset_digest(entries: list[dict[str, object]]) -> str:
    digest = hashlib.sha256()
    for entry in sorted(entries, key=lambda item: str(item["path"])):
        digest.update(str(entry["path"]).encode("utf-8"))
        digest.update(b"\0")
        digest.update(str(entry["sha256"]).encode("ascii"))
        digest.update(b"\n")
    return digest.hexdigest()


def split_manifest(
    *,
    kind: str,
    tensor_contract: dict[str, object],
    sequence_contract: dict[str, object],
    sequence_summaries: dict[str, dict[str, object]],
    metadata_entries: list[dict[str, object]],
    file_entries: list[dict[str, object]],
) -> dict[str, object]:
    """Build the per-kind compatibility Manifest requested by A.

    The field names intentionally follow the previously accepted
    no_target_v03_manifest.json schema while preserving temporal-sequence
    metadata needed for N/R gate evaluation.
    """
    selected_files = [entry for entry in file_entries if entry["kind"] == kind]
    selected_sequence_ids = {
        str(entry["sequence_id"]) for entry in selected_files
    }
    selected_metadata = [
        entry
        for entry in metadata_entries
        if entry["sequence_id"] in selected_sequence_ids
    ]
    selected_summaries = {
        sequence_id: summary
        for sequence_id, summary in sequence_summaries.items()
        if sequence_id in selected_sequence_ids
    }
    active_values = [int(entry["active_pixel_count"]) for entry in selected_files]
    event_values = [int(entry["event_count"]) for entry in selected_files]
    label = "NO_TARGET" if kind == "no-target" else "TARGET"
    return {
        "document_id": f"B_TO_A_{label}_SEQ_V03_MANIFEST_001",
        "request_document": "A_TO_B_V04_REQUEST_001",
        "model_version": "model_v03",
        "base_spec_version": "common_v1.5",
        "dataset_version": "v03_temporal_sequences_1",
        "purpose": (
            f"A PS temporal gate N/R tuning; {kind} contiguous sequences; "
            "not a retraining dataset"
        ),
        "source_directory": "ai/temporal_sequences_v03_private",
        "tensor_contract": tensor_contract,
        "sequence_contract": sequence_contract,
        "session_count": len(selected_summaries),
        "sample_count": len(selected_files),
        "split_counts": {"test": len(selected_files)},
        "session_metadata_file_count": len(selected_metadata),
        "dataset_content_sha256": dataset_digest(selected_files),
        "audit_images_included": False,
        "session_summaries": selected_summaries,
        "split_summaries": {
            "test": {
                "sample_count": len(selected_files),
                "active_pixel_count": numerical_summary(active_values),
                "event_count": numerical_summary(event_values),
            }
        },
        "session_metadata_files": selected_metadata,
        "files": selected_files,
        "validation": {
            "npz_format_errors": 0,
            "frame_sequence_index_gaps": 0,
            "mixed_session_errors": 0,
            "target_presence_contract_errors": 0,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument(
        "--no-target-manifest",
        type=Path,
        default=DEFAULT_NO_TARGET_MANIFEST,
    )
    parser.add_argument(
        "--target-manifest",
        type=Path,
        default=DEFAULT_TARGET_MANIFEST,
    )
    parser.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE)
    args = parser.parse_args()

    source = args.source.resolve()
    manifest_path = args.manifest.resolve()
    no_target_manifest_path = args.no_target_manifest.resolve()
    target_manifest_path = args.target_manifest.resolve()
    archive_path = args.archive.resolve()
    summary_paths = sorted(source.glob("*/sequence_summary.json"))
    if not summary_paths:
        raise ValueError(f"연속 시퀀스가 없습니다: {source}")

    kind_counts: Counter[str] = Counter()
    total_frames = 0
    all_npz_entries: list[dict[str, object]] = []
    metadata_entries: list[dict[str, object]] = []
    sequence_summaries: dict[str, dict[str, object]] = {}
    archive_source_files: list[tuple[str, bytes]] = []

    for summary_path in summary_paths:
        sequence_directory = summary_path.parent
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        sequence_id = str(summary["sequence_id"])
        kind = str(summary["kind"])
        frame_count = int(summary["frame_count"])
        if sequence_directory.name != sequence_id:
            raise ValueError(
                f"폴더명과 sequence_id 불일치: {sequence_directory.name} / {sequence_id}"
            )
        if kind not in {"target", "no-target"}:
            raise ValueError(f"{sequence_id}: 잘못된 kind={kind}")
        if summary.get("event_tensor_time_model") != "single_adjacent_frame_difference":
            raise ValueError(f"{sequence_id}: Event Window 모델 불일치")
        if not np.isclose(float(summary["nominal_frame_period_ms"]), 1000.0 / 30.0):
            raise ValueError(f"{sequence_id}: 30 FPS / 33.333 ms 계약 불일치")

        verification = verify_sequence_directory(
            sequence_directory,
            kind,
            frame_count,
        )
        session_paths = sorted(sequence_directory.glob("session_*.json"))
        if len(session_paths) != 1:
            raise ValueError(
                f"{sequence_id}: Session JSON은 정확히 1개여야 합니다."
            )
        npz_paths = sorted(sequence_directory.glob("sample_*.npz"))
        active_values: list[int] = []
        event_values: list[int] = []
        target_coordinates: list[list[int]] = []

        for sample_path in npz_paths:
            data = sample_path.read_bytes()
            with np.load(sample_path, allow_pickle=False) as sample:
                tensor = sample["input_tensor"]
                if tensor.shape != (64, 64, 2) or tensor.dtype != np.int8:
                    raise ValueError(
                        f"{sample_path}: input_tensor 형상/dtype 오류"
                    )
                if int(tensor.min()) < 0 or int(tensor.max()) > 127:
                    raise ValueError(f"{sample_path}: INT8 Event 범위 오류")
                if scalar(sample, "capture_session_id") != sequence_id:
                    raise ValueError(f"{sample_path}: sequence_id 불일치")
                if float(scalar(sample, "camera_fps")) != 30.0:
                    raise ValueError(f"{sample_path}: camera_fps가 30이 아닙니다.")
                active = int(np.count_nonzero(tensor))
                event_count = int(tensor.astype(np.int64).sum())
                active_values.append(active)
                event_values.append(event_count)
                entry: dict[str, object] = {
                    "path": (
                        f"{PACKAGE_ROOT}/sequences/{sequence_id}/"
                        f"{sample_path.name}"
                    ),
                    "size_bytes": len(data),
                    "sha256": sha256_bytes(data),
                    "sequence_id": sequence_id,
                    "kind": kind,
                    "frame_sequence_index": int(
                        scalar(sample, "frame_sequence_index")
                    ),
                    "active_pixel_count": active,
                    "event_count": event_count,
                }
                if kind == "target":
                    target_xy = [int(value) for value in sample["target_xy"]]
                    entry["target_xy"] = target_xy
                    target_coordinates.append(target_xy)
                all_npz_entries.append(entry)
            archive_source_files.append((str(entry["path"]), data))

        for metadata_path in (session_paths[0], summary_path):
            data = metadata_path.read_bytes()
            archive_name = (
                f"{PACKAGE_ROOT}/sequences/{sequence_id}/{metadata_path.name}"
            )
            metadata_entries.append(
                {
                    "path": archive_name,
                    "size_bytes": len(data),
                    "sha256": sha256_bytes(data),
                    "sequence_id": sequence_id,
                    "kind": kind,
                }
            )
            archive_source_files.append((archive_name, data))

        sequence_summaries[sequence_id] = {
            "kind": kind,
            "frame_count": frame_count,
            "frame_sequence_index": {
                "start": verification["frame_sequence_index_start"],
                "end": verification["frame_sequence_index_end"],
                "step": verification["frame_sequence_index_step"],
            },
            "active_pixel_count": numerical_summary(active_values),
            "event_count": numerical_summary(event_values),
            "target_xy_first": (
                target_coordinates[0] if target_coordinates else None
            ),
            "target_xy_last": (
                target_coordinates[-1] if target_coordinates else None
            ),
        }
        kind_counts[kind] += 1
        total_frames += frame_count

    for kind in ("target", "no-target"):
        if not 3 <= kind_counts[kind] <= 5:
            raise ValueError(
                f"{kind} 시퀀스는 3~5개여야 합니다: {kind_counts[kind]}"
            )

    document_entries: list[dict[str, object]] = []
    for document_path in (APPROVAL_DOCUMENT, RESPONSE_DOCUMENT):
        if not document_path.is_file():
            raise FileNotFoundError(f"필수 회신 문서 누락: {document_path}")
        data = document_path.read_bytes()
        archive_name = f"{PACKAGE_ROOT}/documents/{document_path.name}"
        document_entries.append(
            {
                "path": archive_name,
                "size_bytes": len(data),
                "sha256": sha256_bytes(data),
            }
        )
        archive_source_files.append((archive_name, data))

    tensor_contract: dict[str, object] = {
        "shape": [64, 64, 2],
        "storage_layout": "HWC_LOGICAL_ONLY",
        "channel_order": "POSITIVE_NEGATIVE",
        "dtype": "int8",
        "event_noise_threshold": 8,
        "camera_fps": 30,
        "event_tensor_time_model": "single_adjacent_frame_difference",
        "nominal_frame_period_ms": 1000.0 / 30.0,
    }
    sequence_contract: dict[str, object] = {
        "frame_sequence_index_start": 1,
        "frame_sequence_index_step": 1,
        "frames_per_sequence_minimum": 60,
        "frames_per_sequence_maximum": 120,
    }
    combined_active_values = [
        int(entry["active_pixel_count"]) for entry in all_npz_entries
    ]
    combined_event_values = [int(entry["event_count"]) for entry in all_npz_entries]
    manifest = {
        "document_id": "B_TO_A_TEMPORAL_SEQUENCES_V03_MANIFEST_001",
        "request_document": "A_TO_B_V04_REQUEST_001",
        "base_spec_version": "common_v1.5",
        "model_version": "model_v03",
        "dataset_version": "v03_temporal_sequences_1",
        "version_lock": {
            "model": "model_v03",
            "weight": "weight_v03",
            "golden": "golden_v03",
            "test_vector": "testvec_v03",
        },
        "purpose": "A PS temporal gate N/R tuning; not a retraining dataset",
        "source_directory": "ai/temporal_sequences_v03_private",
        "tensor_contract": tensor_contract,
        "sequence_contract": sequence_contract,
        "sequence_counts": dict(sorted(kind_counts.items())),
        "sequence_count": sum(kind_counts.values()),
        "session_count": sum(kind_counts.values()),
        "sample_count": total_frames,
        "split_counts": {"test": total_frames},
        "sequence_summaries": sequence_summaries,
        "session_summaries": sequence_summaries,
        "split_summaries": {
            "test": {
                "sample_count": total_frames,
                "active_pixel_count": numerical_summary(combined_active_values),
                "event_count": numerical_summary(combined_event_values),
            }
        },
        "dataset_content_sha256": dataset_digest(all_npz_entries),
        "audit_images_included": False,
        "session_metadata_file_count": len(metadata_entries),
        "session_metadata_files": metadata_entries,
        "metadata_files": metadata_entries,
        "documents": document_entries,
        "files": all_npz_entries,
        "validation": {
            "npz_format_errors": 0,
            "frame_sequence_index_gaps": 0,
            "mixed_session_errors": 0,
            "target_presence_contract_errors": 0,
        },
    }
    manifest_data = (
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    ).encode("utf-8")
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_bytes(manifest_data)

    per_kind_manifests = (
        (
            no_target_manifest_path,
            split_manifest(
                kind="no-target",
                tensor_contract=tensor_contract,
                sequence_contract=sequence_contract,
                sequence_summaries=sequence_summaries,
                metadata_entries=metadata_entries,
                file_entries=all_npz_entries,
            ),
        ),
        (
            target_manifest_path,
            split_manifest(
                kind="target",
                tensor_contract=tensor_contract,
                sequence_contract=sequence_contract,
                sequence_summaries=sequence_summaries,
                metadata_entries=metadata_entries,
                file_entries=all_npz_entries,
            ),
        ),
    )
    manifest_outputs = [(manifest_path, manifest_data)]
    for output_path, payload in per_kind_manifests:
        output_data = (
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
        ).encode("utf-8")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(output_data)
        manifest_outputs.append((output_path, output_data))

    for output_path, output_data in manifest_outputs:
        archive_source_files.append(
            (f"{PACKAGE_ROOT}/manifest/{output_path.name}", output_data)
        )
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(archive_path, "w") as archive:
        for archive_name, data in sorted(archive_source_files):
            zip_entry(archive, archive_name, data)

    expected_data = dict(archive_source_files)
    with ZipFile(archive_path, "r") as archive:
        if archive.testzip() is not None:
            raise ValueError("ZIP CRC 검증 실패")
        if set(archive.namelist()) != set(expected_data):
            raise ValueError("ZIP 파일 목록이 원본과 다릅니다.")
        for name, data in expected_data.items():
            if archive.read(name) != data:
                raise ValueError(f"ZIP 내부 바이트 불일치: {name}")

    print(f"[PASS] target sequences: {kind_counts['target']}")
    print(f"[PASS] no-target motion sequences: {kind_counts['no-target']}")
    print(f"[PASS] contiguous NPZ frames: {total_frames}")
    print("[PASS] frame_sequence_index step=1 / NPZ checksum / ZIP CRC")
    print(f"[PASS] Manifest: {display_path(manifest_path)}")
    print(f"[PASS] No-target Manifest: {display_path(no_target_manifest_path)}")
    print(f"[PASS] Target Manifest: {display_path(target_manifest_path)}")
    print(f"[PASS] ZIP: {display_path(archive_path)}")
    print(f"SHA256 {sha256_bytes(archive_path.read_bytes())}")


if __name__ == "__main__":
    main()
