#!/usr/bin/env python3
"""Evaluate the frozen E2 masked x1 checkpoint without opening external Test data."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import torch

from train import INPUT_NORMALIZATION, TinyCNN


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)


def write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    write_text_atomic(path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def split_key(path_text: str) -> str:
    path = Path(path_text)
    return f"{path.parent.name}/{path.name}"


def ensure_frozen_membership(
    candidate_split: dict[str, Any], frozen_split: dict[str, Any]
) -> None:
    if candidate_split.get("test_evaluated") is not False:
        raise RuntimeError("E2 split must have test_evaluated=false")
    if candidate_split.get("external_test_used", False):
        raise RuntimeError("E2 split reports external Test use")
    for group in ("splits", "no_target_splits"):
        for name in ("train", "validation"):
            actual = {split_key(value) for value in candidate_split[group][name]}
            expected = {split_key(value) for value in frozen_split[group][name]}
            if actual != expected:
                missing = sorted(expected - actual)[:5]
                extra = sorted(actual - expected)[:5]
                raise RuntimeError(
                    f"E2 {group}.{name} differs from frozen split: "
                    f"missing={missing}, extra={extra}"
                )
        if candidate_split[group].get("test"):
            raise RuntimeError(f"E2 {group}.test must be empty")


def load_model(checkpoint_path: Path) -> tuple[dict[str, Any], TinyCNN]:
    checkpoint = torch.load(checkpoint_path, map_location="cpu")
    model = TinyCNN()
    model.load_state_dict(checkpoint["model_state_dict"])
    model.eval()
    return checkpoint, model


def evaluate_paths(
    model: TinyCNN,
    paths: list[str],
    *,
    keep_rows: bool,
    batch_size: int = 256,
) -> tuple[int, int, list[dict[str, Any]]]:
    total = 0
    correct = 0
    rows: list[dict[str, Any]] = []

    for start in range(0, len(paths), batch_size):
        chunk = paths[start : start + batch_size]
        tensors: list[np.ndarray] = []
        metadata: list[dict[str, Any]] = []
        for path_text in chunk:
            path = Path(path_text)
            if not path.is_file():
                raise FileNotFoundError(f"Split sample missing: {path}")
            with np.load(path, allow_pickle=False) as sample:
                tensor = sample["input_tensor"]
                if tensor.shape != (64, 64, 2) or tensor.dtype != np.int8:
                    raise RuntimeError(f"Invalid E2 tensor: {path}")
                if int(sample["target_present_ground_truth"]) != 1:
                    raise RuntimeError(f"Target split contains no-target sample: {path}")
                label_x, label_y = (int(value) for value in sample["heatmap_xy"])
                metadata.append(
                    {
                        "sample_path": str(path),
                        "capture_session_id": str(sample["capture_session_id"].item()),
                        "capture_split": str(sample["capture_split"].item()),
                        "sample_index": int(sample["sample_index"]),
                        "raw_current_frame_sha256": str(
                            sample["raw_current_frame_sha256"].item()
                        ),
                        "label_x": label_x,
                        "label_y": label_y,
                    }
                )
                tensors.append(
                    np.transpose(tensor, (2, 0, 1)).astype(np.float32)
                    / INPUT_NORMALIZATION
                )

        batch = torch.from_numpy(np.stack(tensors, axis=0))
        with torch.no_grad():
            output = model(batch)[:, 0, :, :]
        flat_output = output.reshape(output.shape[0], -1)
        flat_prediction = torch.argmax(flat_output, dim=1)
        top_scores = torch.max(flat_output, dim=1).values

        for index, record in enumerate(metadata):
            flat = int(flat_prediction[index].item())
            pred_y, pred_x = divmod(flat, 8)
            d_cell = max(
                abs(pred_x - int(record["label_x"])),
                abs(pred_y - int(record["label_y"])),
            )
            hit = d_cell == 0
            total += 1
            correct += int(hit)
            if keep_rows:
                rows.append(
                    {
                        **record,
                        "pred_x": pred_x,
                        "pred_y": pred_y,
                        "correct": int(hit),
                        "d_cell": d_cell,
                        "pixel_error": 8 * d_cell,
                        "top_score_fp32": float(top_scores[index].item()),
                    }
                )
    return total, correct, rows


def percentile(values: list[int], q: float) -> float:
    if not values:
        raise RuntimeError("Cannot calculate a percentile from an empty Validation set")
    return float(np.percentile(np.asarray(values, dtype=np.float64), q))


def write_rows(path: Path, rows: list[dict[str, Any]]) -> None:
    fieldnames = [
        "sample_path",
        "capture_session_id",
        "capture_split",
        "sample_index",
        "raw_current_frame_sha256",
        "label_x",
        "label_y",
        "pred_x",
        "pred_y",
        "correct",
        "d_cell",
        "pixel_error",
        "top_score_fp32",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--history", type=Path, required=True)
    parser.add_argument("--split", type=Path, required=True)
    parser.add_argument("--frozen-split", type=Path, required=True)
    parser.add_argument("--dataset-manifest", type=Path, required=True)
    parser.add_argument("--color-gate-metrics", type=Path, required=True)
    parser.add_argument("--metrics-output", type=Path, required=True)
    parser.add_argument("--per-frame-output", type=Path, required=True)
    parser.add_argument("--histogram-output", type=Path, required=True)
    parser.add_argument("--experiment-id", default="E2_MASK_X1_FP32")
    parser.add_argument("--model-candidate", default="model_v04_demo_masked_x1")
    parser.add_argument("--input-preprocess", default="color_masked_event_v01")
    parser.add_argument("--deployment", default="PS-managed INPUT_SRC=0 demo only")
    args = parser.parse_args()

    candidate_split = read_json(args.split)
    frozen_split = read_json(args.frozen_split)
    ensure_frozen_membership(candidate_split, frozen_split)
    if frozen_split.get("external_test_used") is not False:
        raise RuntimeError("Frozen split must explicitly record external_test_used=false")
    if frozen_split.get("test_evaluated") is not False:
        raise RuntimeError("Frozen split must explicitly record test_evaluated=false")

    checkpoint, model = load_model(args.checkpoint)
    train_total, train_correct, _ = evaluate_paths(
        model, candidate_split["splits"]["train"], keep_rows=False
    )
    val_total, val_correct, rows = evaluate_paths(
        model, candidate_split["splits"]["validation"], keep_rows=True
    )
    if val_total != 1128:
        raise RuntimeError(f"Frozen target Validation count mismatch: {val_total} != 1128")

    validation_errors = [int(row["pixel_error"]) for row in rows]
    per_cell_count = [0] * 64
    per_cell_correct = [0] * 64
    for row in rows:
        cell = int(row["label_y"]) * 8 + int(row["label_x"])
        per_cell_count[cell] += 1
        per_cell_correct[cell] += int(row["correct"])

    train_sessions = set(candidate_split["capture_sessions"]["train"])
    train_sessions.update(candidate_split["no_target_capture_sessions"]["train"])
    validation_sessions = set(candidate_split["capture_sessions"]["validation"])
    validation_sessions.update(
        candidate_split["no_target_capture_sessions"]["validation"]
    )
    overlap = sorted(train_sessions & validation_sessions)
    color = read_json(args.color_gate_metrics)
    if color.get("external_test_used") is not False:
        raise RuntimeError("Color Gate evidence includes external Test")
    color_tpr = float(color["overall"]["tpr_recall"])
    color_fpr = float(color["overall"]["fpr"])
    history = read_json(args.history)
    best_epoch = int(history["best_epoch"])
    score_auc = float(history["validation_metrics"]["score_auc"])
    median_px = percentile(validation_errors, 50)
    p95_px = percentile(validation_errors, 95)
    zero_sample_cells = sum(count == 0 for count in per_cell_count)
    val_accuracy = val_correct / val_total

    gates = {
        "validation_session_overlap_eq_0": len(overlap) == 0,
        "validation_cell_accuracy_gte_0_90": val_accuracy >= 0.90,
        "validation_pixel_error_p95_lte_8": p95_px <= 8.0,
        "validation_pixel_error_median_lte_4": median_px <= 4.0,
        "validation_zero_sample_cells_eq_0": zero_sample_cells == 0,
        "color_gate_tpr_gte_0_95": color_tpr >= 0.95,
        "color_gate_fpr_lte_0_01": color_fpr <= 0.01,
    }
    metrics: dict[str, Any] = {
        "experiment_id": args.experiment_id,
        "profile_id": "DEMO_BLUE_01",
        "model_candidate": args.model_candidate,
        "input_preprocess": args.input_preprocess,
        "deployment": args.deployment,
        "dataset_manifest_sha256": sha256_file(args.dataset_manifest),
        "split_sha256": sha256_file(args.frozen_split),
        "e2_split_sha256": sha256_file(args.split),
        "checkpoint_sha256": sha256_file(args.checkpoint),
        "history_sha256": sha256_file(args.history),
        "seed": int(checkpoint["training"]["seed"]),
        "epoch": int(checkpoint["training"]["epochs_requested"]),
        "best_epoch": best_epoch,
        "train_target_sample_count": train_total,
        "validation_target_sample_count": val_total,
        "train_cell_accuracy": train_correct / train_total,
        "validation_cell_accuracy": val_accuracy,
        "validation_median_px": median_px,
        "validation_p95_px": p95_px,
        "score_auc": score_auc,
        "per_cell_count": per_cell_count,
        "per_cell_correct": per_cell_correct,
        "validation_zero_sample_cell_count": zero_sample_cells,
        "train_validation_session_overlap_count": len(overlap),
        "train_validation_session_overlap": overlap,
        "color_gate_tpr": color_tpr,
        "color_gate_fpr": color_fpr,
        "evaluation_protocol": {
            "input": "masked HWC int8 -> CHW float32 / 127.0",
            "prediction": "YX raster first argmax of 8x8 output",
            "label": "current-frame exact one-hot heatmap_xy",
            "pixel_error": "8 * Chebyshev cell distance",
            "augmentation": "none",
            "external_test_used": False,
        },
        "gates": gates,
        "fp32_gate_pass": all(gates.values()),
        "int8_allowed": all(gates.values()),
        "external_test_used": False,
    }

    histogram = {
        "experiment_id": args.experiment_id,
        "validation_sample_count": val_total,
        "d_cell_histogram": {
            str(key): value
            for key, value in sorted(
                Counter(int(row["d_cell"]) for row in rows).items()
            )
        },
        "pixel_error_histogram": {
            str(key): value
            for key, value in sorted(Counter(validation_errors).items())
        },
        "median_px": median_px,
        "p95_px": p95_px,
        "external_test_used": False,
    }
    write_rows(args.per_frame_output, rows)
    write_json_atomic(args.histogram_output, histogram)
    write_json_atomic(args.metrics_output, metrics)
    print(json.dumps(metrics, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
