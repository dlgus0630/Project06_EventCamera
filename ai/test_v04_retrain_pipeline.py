#!/usr/bin/env python3
"""Fast self-test for v04 provenance, leakage, balance and temporal gates."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from collect_temporal_sequences import SequenceRecord, save_completed_sequence
from dataset import (
    COLLECTION_VERSION,
    V04_COLLECTION_VERSION,
    CameraConfig,
    CaptureMetadata,
    TargetDetection,
    build_audit_image,
    build_one_hot_heatmap,
    map_source_to_label,
    save_dataset_sample,
    save_no_target_sample,
    validate_dataset_sample,
    validate_no_target_sample,
)
from run_v04_candidates import CANDIDATES, command_for
from temporal_gate_eval import apply_gate
from train import EventHeatmapDataset
from v04_retrain_contract import (
    ROOT,
    assert_external_sessions_absent,
    manifest_samples,
    sample_path_index,
    verify_external_lock,
)


def make_tensor(heatmap_x: int, heatmap_y: int) -> np.ndarray:
    tensor = np.zeros((64, 64, 2), dtype=np.int8)
    y0 = heatmap_y * 8
    x0 = heatmap_x * 8
    tensor[y0 : y0 + 2, x0 : x0 + 4, 0] = 20
    return tensor


def main() -> None:
    verify_external_lock()
    with tempfile.TemporaryDirectory(dir="/tmp") as temporary_text:
        temporary = Path(temporary_text)
        frame = np.zeros((64, 64, 3), dtype=np.uint8)
        mask = np.zeros((64, 64), dtype=np.uint8)
        audit = build_audit_image(frame, mask)
        label = map_source_to_label(20, 20, 64, 64)
        tensor = make_tensor(label.heatmap_x, label.heatmap_y)

        target_paths = []
        for index, version in enumerate(
            (COLLECTION_VERSION, V04_COLLECTION_VERSION), start=1
        ):
            path = save_dataset_sample(
                temporary / "target",
                index,
                tensor,
                build_one_hot_heatmap(label),
                label,
                64,
                64,
                8,
                capture_metadata=CaptureMetadata(
                    f"self_target_{index}",
                    "train",
                    index,
                    2,
                    30.0,
                    collection_version=version,
                ),
                audit_image=audit,
                target_marker_area=500.0,
            )
            assert validate_dataset_sample(path).collection_version == version
            target_paths.append(path)

        negative_path = save_no_target_sample(
            temporary / "negative",
            1,
            tensor,
            64,
            64,
            8,
            capture_metadata=CaptureMetadata(
                "self_negative",
                "train",
                1,
                2,
                30.0,
                collection_version=V04_COLLECTION_VERSION,
            ),
            audit_image=audit,
        )
        targets = [validate_dataset_sample(path) for path in target_paths]
        negative = validate_no_target_sample(negative_path)
        balanced = EventHeatmapDataset(
            targets,
            [negative],
            balance_classes=True,
        )
        assert balanced.class_balance == {
            "enabled": True,
            "positive_entries": 2,
            "negative_entries": 2,
        }

        try:
            assert_external_sessions_absent(
                [SimpleNamespace(capture_session_id="nt_seq_01_hand_motion")]
            )
        except RuntimeError:
            pass
        else:
            raise AssertionError("외부 Test Session 누수를 허용했습니다.")
        external_copy = SimpleNamespace(
            capture_session_id="renamed_session",
            path=ROOT
            / "ai/temporal_sequences_v03_private/nt_seq_01_hand_motion/"
            "sample_000001.npz",
        )
        try:
            assert_external_sessions_absent([external_copy])
        except RuntimeError:
            pass
        else:
            raise AssertionError("외부 Test NPZ SHA 누수를 허용했습니다.")

        sequence_records = [
            SequenceRecord(
                input_tensor=tensor,
                frame_bgr=frame,
                target_mask=mask,
                detection=None,
                captured_at_utc="2026-08-28T00:00:00.000+00:00",
            )
            for _ in range(60)
        ]
        sequence_path = save_completed_sequence(
            records=sequence_records,
            kind="no-target",
            sequence_id="self_gate_validation",
            output_root=temporary / "sequences",
            config=CameraConfig(device=2, width=64, height=64, fps=30),
            noise_threshold=8,
            capture_split="validation",
            environment_note="self-test",
            detector_settings={
                "hue_low": 88,
                "hue_high": 118,
                "saturation_minimum": 120,
                "value_minimum": 100,
                "minimum_area": 400,
                "maximum_area": 5000,
            },
            collection_version=V04_COLLECTION_VERSION,
            model_version="model_v04",
            candidate_selection_allowed=True,
        )
        summary = json.loads(
            (sequence_path / "sequence_summary.json").read_text(encoding="utf-8")
        )
        assert summary["training_allowed"] is False
        assert summary["candidate_selection_allowed"] is True
        assert summary["collection_version"] == V04_COLLECTION_VERSION

    rows = []
    for prefix, kind, score in (
        ("nt", "no-target", 0),
        ("tgt", "target", 10),
    ):
        for sequence_index in range(3):
            for frame_index in range(1, 7):
                rows.append(
                    {
                        "sequence_id": f"{prefix}_{sequence_index}",
                        "kind": kind,
                        "frame_sequence_index": frame_index,
                        "target_x": 20,
                        "target_y": 20,
                        "target_score": score,
                    }
                )
    gate = apply_gate(rows, score_th=1, consecutive_frames=3, radius_px=0)
    assert gate["no_target_false_sequence_count"] == 0
    assert gate["target_acquired_sequence_count"] == 3
    assert gate["first_pass_frames"] == [3, 3, 3]

    absolute_sample = SimpleNamespace(path=ROOT / "ai/self_path_key.npz")
    indexed = sample_path_index([absolute_sample])
    assert manifest_samples(
        indexed, ["ai/self_path_key.npz"], "self-test"
    ) == [absolute_sample]

    expected_candidate_arguments = {
        "candidate_a": {
            "--freeze-backbone",
            "--learning-rate=0.0002",
            "--score-weight=2.0",
            "--negative-margin=0.5",
            "--selection-auc-weight=1.0",
        },
        "candidate_b": {
            "--no-freeze-backbone",
            "--learning-rate=0.0001",
            "--score-weight=2.0",
            "--negative-margin=0.5",
            "--selection-auc-weight=1.0",
        },
        "candidate_c": {
            "--no-freeze-backbone",
            "--learning-rate=5e-05",
            "--score-weight=4.0",
            "--negative-margin=1.0",
            "--selection-auc-weight=2.0",
        },
        "candidate_d": {
            "--no-freeze-backbone",
            "--learning-rate=5e-05",
            "--localization-weight=8.0",
            "--score-weight=2.0",
            "--negative-margin=0.5",
            "--selection-auc-weight=1.0",
            "--augment-train-d4",
        },
        "candidate_e": {
            "--no-freeze-backbone",
            "--init-checkpoint=weights/v04_candidates/candidate_b.pt",
            "--learning-rate=2e-05",
            "--localization-weight=8.0",
            "--score-weight=0.5",
            "--negative-margin=0.5",
            "--selection-auc-weight=1.0",
            "--augment-train-d4",
        },
        "candidate_f": {
            "--no-freeze-backbone",
            "--init-checkpoint=weights/v04_candidates/candidate_b.pt",
            "--learning-rate=2e-05",
            "--localization-weight=2.0",
            "--score-weight=2.0",
            "--negative-margin=0.5",
            "--selection-auc-weight=1.0",
            "--hard-negative-top-fraction=0.5",
            "--hard-negative-repeats=3",
        },
    }
    for candidate in CANDIDATES:
        command = command_for(candidate)
        assert "--no-evaluate-test" in command
        assert "--balance-train-classes" in command
        assert "ai/temporal_sequences_v03_private" not in " ".join(command)
        normalized = set(command)
        for argument in expected_candidate_arguments[candidate.name]:
            if "=" in argument:
                option, value = argument.split("=", maxsplit=1)
                assert option in command
                assert command[command.index(option) + 1] == value
            else:
                assert argument in normalized
    print("[PASS] v03/v04 collection provenance round-trip")
    print("[PASS] external 540 leakage guard")
    print("[PASS] deterministic target/no-target 1:1 balance")
    print("[PASS] v04 contiguous Validation metadata")
    print("[PASS] temporal N/R gate semantics")
    print("[PASS] relative/absolute Manifest path normalization")
    print("[PASS] candidate A/B/C Test-blind commands")


if __name__ == "__main__":
    main()
