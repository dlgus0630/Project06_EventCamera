#!/usr/bin/env python3
"""Compare candidate and calibration choices on Validation only."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import torch

from dataset import (
    HEATMAP_CELL_SIZE,
    HEATMAP_WIDTH,
    build_quality_distribution,
    inspect_dataset_directory,
    inspect_no_target_directory,
)
from export_b_delivery import (
    build_quantization,
    build_result_summary,
    load_model,
    run_integer_inference,
)
from run_v04_candidates import CANDIDATES
from train import INPUT_NORMALIZATION
from v04_retrain_contract import (
    EXISTING_NO_TARGET_DIRECTORY,
    EXISTING_TARGET_DIRECTORY,
    NO_TARGET_DIRECTORY,
    ROOT,
    TARGET_DIRECTORY,
    assert_external_sessions_absent,
    manifest_samples,
    sample_path_index,
)


def auc_probability(positive: list[int], negative: list[int]) -> float:
    pos = np.asarray(positive, dtype=np.int16)[:, None]
    neg = np.asarray(negative, dtype=np.int16)[None, :]
    return float(np.mean((pos > neg) + 0.5 * (pos == neg)))


def choose_threshold(positive: list[int], negative: list[int]) -> dict[str, object]:
    pos = np.asarray(positive, dtype=np.int16)
    neg = np.asarray(negative, dtype=np.int16)
    candidates = []
    for threshold in range(-128, 128):
        candidates.append(
            {
                "score_th": threshold,
                "tpr": float(np.mean(pos > threshold)),
                "fpr": float(np.mean(neg > threshold)),
            }
        )
    eligible = [entry for entry in candidates if entry["tpr"] >= 0.95]
    if eligible:
        selected = min(
            eligible,
            key=lambda entry: (
                entry["fpr"],
                -entry["tpr"],
                -entry["score_th"],
            ),
        )
        policy = "minimum_fpr_subject_to_tpr_at_least_0.95"
    else:
        selected = max(
            candidates,
            key=lambda entry: (
                entry["tpr"] - entry["fpr"],
                entry["tpr"],
                -entry["fpr"],
            ),
        )
        policy = "fallback_best_youden_no_threshold_reached_tpr_0.95"
    return {**selected, "policy": policy}


def load_samples():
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
    return targets, no_targets


def evaluate_choice(
    checkpoint_path: Path,
    split: dict[str, object],
    targets,
    no_targets,
    calibration_mode: str,
) -> dict[str, object]:
    _, model = load_model(checkpoint_path)
    target_by_path = sample_path_index(targets)
    no_target_by_path = sample_path_index(no_targets)
    train_target = manifest_samples(
        target_by_path, split["splits"]["train"], "Train target"
    )
    train_negative = manifest_samples(
        no_target_by_path,
        split["no_target_splits"]["train"],
        "Train no-target",
    )
    calibration = list(train_target)
    if calibration_mode == "target_plus_motion_negative":
        calibration.extend(train_negative)
    quantization = build_quantization(model, calibration)

    target_validation = manifest_samples(
        target_by_path,
        split["splits"]["validation"],
        "Validation target",
    )
    negative_validation = manifest_samples(
        no_target_by_path,
        split["no_target_splits"]["validation"],
        "Validation no-target",
    )
    target_scores: list[int] = []
    no_target_scores: list[int] = []
    int8_hits = 0
    fp32_hits = 0
    agreements = 0
    errors_px: list[float] = []
    for sample in target_validation:
        with np.load(sample.path, allow_pickle=False) as payload:
            tensor = payload["input_tensor"]
        result = build_result_summary(
            run_integer_inference(tensor, quantization)["conv4"]
        )
        target_scores.append(result["target_score"])
        if (result["heatmap_x"], result["heatmap_y"]) == (
            sample.heatmap_x,
            sample.heatmap_y,
        ):
            int8_hits += 1
        errors_px.append(
            float(
                max(
                    abs(result["target_x"] - sample.target_x),
                    abs(result["target_y"] - sample.target_y),
                )
            )
        )
        chw = np.transpose(tensor, (2, 0, 1)).astype(np.float32)
        chw /= INPUT_NORMALIZATION
        with torch.no_grad():
            logits = model(torch.from_numpy(chw).unsqueeze(0))
        flat = int(torch.argmax(logits.reshape(-1)).item())
        fp32_y, fp32_x = divmod(flat, HEATMAP_WIDTH)
        if (fp32_x, fp32_y) == (sample.heatmap_x, sample.heatmap_y):
            fp32_hits += 1
        if (fp32_x, fp32_y) == (result["heatmap_x"], result["heatmap_y"]):
            agreements += 1
    for sample in negative_validation:
        with np.load(sample.path, allow_pickle=False) as payload:
            tensor = payload["input_tensor"]
        result = build_result_summary(
            run_integer_inference(tensor, quantization)["conv4"]
        )
        no_target_scores.append(result["target_score"])

    count = len(target_validation)
    threshold = choose_threshold(target_scores, no_target_scores)
    return {
        "calibration_mode": calibration_mode,
        "calibration_sample_count": len(calibration),
        "validation_target_count": count,
        "validation_no_target_count": len(negative_validation),
        "score_auc": auc_probability(target_scores, no_target_scores),
        "selected_threshold": threshold,
        "fp32_cell_accuracy": fp32_hits / count,
        "int8_cell_accuracy": int8_hits / count,
        "fp32_to_int8_accuracy_drop": (fp32_hits - int8_hits) / count,
        "fp32_int8_cell_agreement": agreements / count,
        "position_error_median_px": float(np.median(errors_px)),
        "position_error_p95_px": float(np.percentile(errors_px, 95)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="v04 INT8 Validation 비교")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("results/v04_candidates/int8_comparison.json"),
    )
    args = parser.parse_args()
    targets, no_targets = load_samples()
    records = []
    for candidate in CANDIDATES:
        checkpoint_path = ROOT / f"weights/v04_candidates/{candidate.name}.pt"
        split_path = ROOT / f"results/v04_candidates/{candidate.name}_split.json"
        if not checkpoint_path.is_file() or not split_path.is_file():
            raise FileNotFoundError(f"후보 산출물 누락: {candidate.name}")
        split = json.loads(split_path.read_text(encoding="utf-8"))
        for mode in ("target_only", "target_plus_motion_negative"):
            metrics = evaluate_choice(
                checkpoint_path,
                split,
                targets,
                no_targets,
                mode,
            )
            records.append(
                {
                    "candidate": candidate.name,
                    "freeze_backbone": candidate.freeze_backbone,
                    "learning_rate": candidate.learning_rate,
                    "init_checkpoint": candidate.init_checkpoint,
                    "localization_weight": candidate.localization_weight,
                    "score_weight": candidate.score_weight,
                    "negative_margin": candidate.negative_margin,
                    "selection_auc_weight": candidate.selection_auc_weight,
                    "augment_train_d4": candidate.augment_train_d4,
                    "hard_negative_top_fraction": (
                        candidate.hard_negative_top_fraction
                    ),
                    "hard_negative_repeats": candidate.hard_negative_repeats,
                    "checkpoint": checkpoint_path.relative_to(ROOT).as_posix(),
                    "split_manifest": split_path.relative_to(ROOT).as_posix(),
                    **metrics,
                }
            )
    ranked = sorted(
        records,
        key=lambda record: (
            record["selected_threshold"]["fpr"],
            -record["selected_threshold"]["tpr"],
            -record["int8_cell_accuracy"],
            -record["score_auc"],
            record["position_error_median_px"],
            record["fp32_to_int8_accuracy_drop"],
        ),
    )
    winner = ranked[0]
    payload = {
        "document_id": "MODEL_V04_INT8_VALIDATION_COMPARISON_001",
        "selection_scope": "validation_only",
        "strict_test_used": False,
        "external_test_used": False,
        "recommended_candidate": winner["candidate"],
        "recommended_checkpoint": winner["checkpoint"],
        "recommended_split_manifest": winner["split_manifest"],
        "recommended_calibration_mode": winner["calibration_mode"],
        "recommended_score_th": winner["selected_threshold"]["score_th"],
        "records": records,
        "ranking": [
            f"{record['candidate']}:{record['calibration_mode']}"
            for record in ranked
        ],
    }
    output_path = ROOT / args.output
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        "Validation-only recommendation: "
        f"{payload['recommended_candidate']} / "
        f"{payload['recommended_calibration_mode']} / "
        f"SCORE_TH={payload['recommended_score_th']}"
    )
    print(f"기록: {output_path}")


if __name__ == "__main__":
    main()
