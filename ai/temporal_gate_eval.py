#!/usr/bin/env python3
"""Shared INT8 inference and temporal-gate evaluation helpers."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from dataset import inspect_dataset_directory, inspect_no_target_directory
from export_b_delivery import (
    build_quantization,
    build_result_summary,
    load_model,
    run_integer_inference,
)
from v04_retrain_contract import (
    EXISTING_NO_TARGET_DIRECTORY,
    EXISTING_TARGET_DIRECTORY,
    NO_TARGET_DIRECTORY,
    TARGET_DIRECTORY,
    assert_external_sessions_absent,
    manifest_samples,
    sample_path_index,
)


def build_selected_quantization(
    checkpoint_path: Path,
    split_path: Path,
    calibration_mode: str,
):
    checkpoint, model = load_model(checkpoint_path)
    if checkpoint.get("model_version") != "model_v04":
        raise RuntimeError("시간축 평가는 model_v04 checkpoint만 허용합니다.")
    split = json.loads(split_path.read_text(encoding="utf-8"))
    targets = []
    no_targets = []
    for directory in (EXISTING_TARGET_DIRECTORY, TARGET_DIRECTORY):
        _, samples, errors, _ = inspect_dataset_directory(directory)
        if errors:
            raise RuntimeError(f"Target Dataset 오류: {errors[0]}")
        targets.extend(samples)
    for directory in (EXISTING_NO_TARGET_DIRECTORY, NO_TARGET_DIRECTORY):
        _, samples, errors = inspect_no_target_directory(directory)
        if errors:
            raise RuntimeError(f"No-target Dataset 오류: {errors[0]}")
        no_targets.extend(samples)
    assert_external_sessions_absent([*targets, *no_targets])
    target_by_path = sample_path_index(targets)
    no_target_by_path = sample_path_index(no_targets)
    calibration = manifest_samples(
        target_by_path, split["splits"]["train"], "Calibration target"
    )
    if calibration_mode == "target_plus_motion_negative":
        calibration.extend(
            manifest_samples(
                no_target_by_path,
                split["no_target_splits"]["train"],
                "Calibration no-target",
            )
        )
    elif calibration_mode != "target_only":
        raise ValueError(f"지원하지 않는 Calibration mode: {calibration_mode}")
    return build_quantization(model, calibration)


def infer_sequence_root(root: Path, quantization) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for sequence_directory in sorted(path for path in root.iterdir() if path.is_dir()):
        summary_path = sequence_directory / "sequence_summary.json"
        if not summary_path.is_file():
            continue
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        kind = str(summary["kind"])
        for sample_path in sorted(sequence_directory.glob("sample_*.npz")):
            with np.load(sample_path, allow_pickle=False) as payload:
                tensor = payload["input_tensor"]
                frame_index = int(payload["frame_sequence_index"])
                result = build_result_summary(
                    run_integer_inference(tensor, quantization)["conv4"]
                )
                row: dict[str, object] = {
                    "sequence_id": sequence_directory.name,
                    "kind": kind,
                    "frame_sequence_index": frame_index,
                    **result,
                }
                if kind == "target":
                    heatmap_x, heatmap_y = (
                        int(value) for value in payload["heatmap_xy"]
                    )
                    target_x, target_y = (
                        int(value) for value in payload["target_xy"]
                    )
                    row.update(
                        {
                            "ground_truth_heatmap_x": heatmap_x,
                            "ground_truth_heatmap_y": heatmap_y,
                            "ground_truth_target_x": target_x,
                            "ground_truth_target_y": target_y,
                            "cell_correct": (
                                result["heatmap_x"] == heatmap_x
                                and result["heatmap_y"] == heatmap_y
                            ),
                            "position_error_chebyshev_px": max(
                                abs(result["target_x"] - target_x),
                                abs(result["target_y"] - target_y),
                            ),
                        }
                    )
                rows.append(row)
    return rows


def score_metrics(rows: list[dict[str, object]], score_th: int) -> dict[str, object]:
    target = [row for row in rows if row["kind"] == "target"]
    negative = [row for row in rows if row["kind"] == "no-target"]
    target_scores = np.asarray([row["target_score"] for row in target], dtype=np.int16)
    negative_scores = np.asarray(
        [row["target_score"] for row in negative], dtype=np.int16
    )
    pairwise_target = target_scores[:, None]
    pairwise_negative = negative_scores[None, :]
    auc = float(
        np.mean(
            (pairwise_target > pairwise_negative)
            + 0.5 * (pairwise_target == pairwise_negative)
        )
    )
    position_errors = np.asarray(
        [row["position_error_chebyshev_px"] for row in target],
        dtype=np.float64,
    )
    return {
        "target_count": len(target),
        "no_target_count": len(negative),
        "score_auc": auc,
        "tpr": float(np.mean(target_scores > score_th)),
        "fpr": float(np.mean(negative_scores > score_th)),
        "target_true_positive_count": int(np.count_nonzero(target_scores > score_th)),
        "no_target_false_positive_count": int(
            np.count_nonzero(negative_scores > score_th)
        ),
        "target_cell_accuracy": float(
            np.mean([bool(row["cell_correct"]) for row in target])
        ),
        "position_error_median_px": float(np.median(position_errors)),
        "position_error_p95_px": float(np.percentile(position_errors, 95)),
    }


def apply_gate(
    rows: list[dict[str, object]],
    score_th: int,
    consecutive_frames: int,
    radius_px: int,
) -> dict[str, object]:
    sequences: dict[str, list[dict[str, object]]] = {}
    for row in rows:
        sequences.setdefault(str(row["sequence_id"]), []).append(row)
    summaries: dict[str, object] = {}
    for sequence_id, sequence_rows in sorted(sequences.items()):
        sequence_rows.sort(key=lambda row: int(row["frame_sequence_index"]))
        run = 0
        previous: tuple[int, int] | None = None
        first_pass: int | None = None
        for row in sequence_rows:
            valid = int(row["target_score"]) > score_th
            coordinate = (int(row["target_x"]), int(row["target_y"]))
            if not valid:
                run = 0
                previous = None
                continue
            stable = (
                previous is not None
                and max(
                    abs(coordinate[0] - previous[0]),
                    abs(coordinate[1] - previous[1]),
                )
                <= radius_px
            )
            run = run + 1 if stable else 1
            previous = coordinate
            if run >= consecutive_frames and first_pass is None:
                first_pass = int(row["frame_sequence_index"])
        summaries[sequence_id] = {
            "kind": sequence_rows[0]["kind"],
            "acquired": first_pass is not None,
            "first_pass_frame": first_pass,
        }
    no_target_false = sum(
        bool(summary["acquired"])
        for summary in summaries.values()
        if summary["kind"] == "no-target"
    )
    target_summaries = [
        summary
        for summary in summaries.values()
        if summary["kind"] == "target"
    ]
    return {
        "score_th": score_th,
        "consecutive_frames": consecutive_frames,
        "radius_px": radius_px,
        "no_target_false_sequence_count": no_target_false,
        "target_acquired_sequence_count": sum(
            bool(summary["acquired"]) for summary in target_summaries
        ),
        "target_sequence_count": len(target_summaries),
        "first_pass_frames": [
            summary["first_pass_frame"] for summary in target_summaries
        ],
        "sequences": summaries,
    }
