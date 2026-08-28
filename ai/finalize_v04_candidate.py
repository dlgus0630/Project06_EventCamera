#!/usr/bin/env python3
"""Promote the validation-selected candidate and evaluate strict Test once."""

from __future__ import annotations

import argparse
import copy
import json
from dataclasses import asdict
from pathlib import Path

import torch

from dataset import inspect_dataset_directory, inspect_no_target_directory
from export_b_delivery import load_model
from train import HybridDetectionLoss, evaluate, make_loader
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


def load_all_samples():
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


def main() -> None:
    parser = argparse.ArgumentParser(description="model_v04 최종 후보 승격")
    parser.add_argument(
        "--comparison",
        type=Path,
        default=Path("results/v04_candidates/int8_comparison.json"),
    )
    parser.add_argument(
        "--gate-validation",
        type=Path,
        default=Path("results/v04_candidates/temporal_gate_validation.json"),
    )
    args = parser.parse_args()
    comparison_path = ROOT / args.comparison
    comparison = json.loads(comparison_path.read_text(encoding="utf-8"))
    if comparison.get("selection_scope") != "validation_only":
        raise RuntimeError("후보 선택은 Validation-only 결과여야 합니다.")
    candidate = str(comparison["recommended_candidate"])
    gate_validation = json.loads(
        (ROOT / args.gate_validation).read_text(encoding="utf-8")
    )
    if gate_validation.get("status") != "PASS":
        raise RuntimeError(
            "Validation 시간축 Gate가 통과하지 않아 FINAL로 승격할 수 없습니다."
        )
    if int(gate_validation["score_th"]) != int(
        comparison["recommended_score_th"]
    ):
        raise RuntimeError("Gate Validation SCORE_TH가 후보 비교 결과와 다릅니다.")
    checkpoint_path = ROOT / str(comparison["recommended_checkpoint"])
    split_path = ROOT / str(comparison["recommended_split_manifest"])
    history_path = ROOT / f"results/v04_candidates/{candidate}_history.json"
    canonical_checkpoint = ROOT / "weights/tiny_cnn_fp32_model_v04.pt"
    canonical_split = ROOT / "results/model_v04_split.json"
    canonical_history = ROOT / "results/model_v04_train_history.json"
    canonical_report = ROOT / "results/model_v04_fp32_accuracy_report.md"
    for output in (
        canonical_checkpoint,
        canonical_split,
        canonical_history,
        canonical_report,
    ):
        if output.exists():
            raise FileExistsError(
                f"최종 Test 재실행 방지를 위해 기존 정본을 덮어쓰지 않습니다: {output}"
            )

    checkpoint, model = load_model(checkpoint_path)
    split = json.loads(split_path.read_text(encoding="utf-8"))
    history = json.loads(history_path.read_text(encoding="utf-8"))
    if checkpoint.get("model_version") != "model_v04":
        raise RuntimeError("후보 checkpoint가 model_v04가 아닙니다.")
    if split.get("test_evaluated") is not False:
        raise RuntimeError("후보 단계에서 이미 Test가 실행됐습니다.")
    targets, no_targets = load_all_samples()
    target_by_path = sample_path_index(targets)
    no_target_by_path = sample_path_index(no_targets)
    test_targets = manifest_samples(
        target_by_path, split["splits"]["test"], "Strict Test target"
    )
    test_negatives = manifest_samples(
        no_target_by_path,
        split["no_target_splits"]["test"],
        "Strict Test no-target",
    )
    if not test_targets:
        raise RuntimeError("잠긴 strict Test target 경로가 없습니다.")
    loss = split["loss"]
    criterion = HybridDetectionLoss(
        localization_weight=float(loss["localization_weight"]),
        score_weight=float(loss["score_weight"]),
        positive_margin=float(loss["positive_margin"]),
        negative_margin=float(loss["negative_margin"]),
        localization_label_smoothing=float(
            loss.get("localization_label_smoothing", 0.0)
        ),
    )
    test_loader = make_loader(
        test_targets,
        batch_size=32,
        shuffle=False,
        seed=42,
        no_target_samples=test_negatives,
    )
    test_metrics = evaluate(model, test_loader, criterion)

    final_checkpoint = copy.deepcopy(checkpoint)
    final_checkpoint["test_metrics"] = asdict(test_metrics)
    final_checkpoint["test_status"] = "EVALUATED_ONCE_FINAL"
    final_checkpoint["selected_candidate"] = candidate
    final_checkpoint["validation_selection_artifact"] = str(args.comparison)
    canonical_checkpoint.parent.mkdir(parents=True, exist_ok=True)
    temporary_checkpoint = canonical_checkpoint.with_suffix(".pt.tmp")
    torch.save(final_checkpoint, temporary_checkpoint)
    temporary_checkpoint.replace(canonical_checkpoint)

    split["test_evaluated"] = True
    split["test_status"] = "EVALUATED_ONCE_FINAL"
    split["selected_candidate"] = candidate
    split["selected_checkpoint"] = str(canonical_checkpoint.relative_to(ROOT))
    split["calibration_mode"] = comparison["recommended_calibration_mode"]
    split["validation_selected_score_th"] = comparison[
        "recommended_score_th"
    ]
    split["validation_selected_gate"] = gate_validation["selected_gate"]
    canonical_split.write_text(
        json.dumps(split, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    history["test_evaluated"] = True
    history["test_status"] = "EVALUATED_ONCE_FINAL"
    history["test_metrics"] = asdict(test_metrics)
    history["selected_candidate"] = candidate
    history["canonical_checkpoint"] = str(canonical_checkpoint.relative_to(ROOT))
    history["final_split_manifest"] = str(canonical_split.relative_to(ROOT))
    history["int8_validation_comparison"] = str(args.comparison)
    history["candidate_validation_records"] = comparison["records"]
    history["candidate_validation_ranking"] = comparison["ranking"]
    history["temporal_gate_validation"] = str(args.gate_validation)
    canonical_history.write_text(
        json.dumps(history, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    canonical_report.write_text(
        "# model_v04 Final FP32 Accuracy Report\n\n"
        f"- Selected Candidate: `{candidate}`\n"
        "- Selection Scope: Validation only\n"
        "- Strict Test Status: `EVALUATED_ONCE_FINAL`\n"
        f"- Target Samples: {test_metrics.positive_sample_count}\n"
        f"- No-target Samples: {test_metrics.negative_sample_count}\n"
        f"- FP32 Cell Accuracy: {test_metrics.positive_cell_accuracy * 100:.2f}%\n"
        f"- FP32 Mean MAE: {test_metrics.target_mean_mae_px:.3f} px\n"
        f"- FP32 Score AUC: {test_metrics.score_auc:.6f}\n"
        f"- FPR at score>0: {test_metrics.false_positive_rate_at_zero:.6f}\n",
        encoding="utf-8",
    )
    print(f"[PASS] strict Test evaluated once: {len(test_targets)} target")
    print(f"[PASS] model_v04 promoted: {canonical_checkpoint}")


if __name__ == "__main__":
    main()
