#!/usr/bin/env python3
"""Create the validation-only FP32 comparison required before Test use."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from run_v04_candidates import CANDIDATES
from v04_retrain_contract import ROOT, load_external_lock


def main() -> None:
    parser = argparse.ArgumentParser(description="model_v04 후보 Validation 비교")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("results/v04_candidates/fp32_comparison.json"),
    )
    args = parser.parse_args()
    locked_sessions = set(load_external_lock()["sequence_ids"])
    records: list[dict[str, object]] = []
    for candidate in CANDIDATES:
        history_path = ROOT / f"results/v04_candidates/{candidate.name}_history.json"
        split_path = ROOT / f"results/v04_candidates/{candidate.name}_split.json"
        if not history_path.is_file() or not split_path.is_file():
            raise FileNotFoundError(f"후보 결과 누락: {candidate.name}")
        history = json.loads(history_path.read_text(encoding="utf-8"))
        split = json.loads(split_path.read_text(encoding="utf-8"))
        if history.get("model_version") != "model_v04":
            raise RuntimeError(f"{candidate.name}: model_version 불일치")
        if history.get("test_evaluated") is not False:
            raise RuntimeError(f"{candidate.name}: 후보 단계 Test가 실행됐습니다.")
        used_sessions = {
            session
            for mapping_name in ("capture_sessions", "no_target_capture_sessions")
            for sessions in split.get(mapping_name, {}).values()
            for session in sessions
        }
        leaked = sorted(used_sessions & locked_sessions)
        if leaked:
            raise RuntimeError(
                f"{candidate.name}: 외부 Test 누수: {', '.join(leaked)}"
            )
        metrics = history["validation_metrics"]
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
                "false_positive_rate_at_zero": metrics[
                    "false_positive_rate_at_zero"
                ],
                "true_positive_rate_at_zero": metrics[
                    "true_positive_rate_at_zero"
                ],
                "cell_accuracy": metrics["positive_cell_accuracy"],
                "score_auc": metrics["score_auc"],
                "target_mean_mae_px": metrics["target_mean_mae_px"],
                "best_epoch": history["best_epoch"],
                "test_evaluated": False,
                "external_test_used": False,
            }
        )
    ranked = sorted(
        records,
        key=lambda record: (
            record["false_positive_rate_at_zero"],
            -record["true_positive_rate_at_zero"],
            -record["cell_accuracy"],
            -record["score_auc"],
            record["target_mean_mae_px"],
        ),
    )
    payload = {
        "document_id": "MODEL_V04_FP32_CANDIDATE_COMPARISON_001",
        "selection_scope": "validation_only",
        "test_used": False,
        "ranking_priority": [
            "lower_fpr_at_same_threshold_0",
            "higher_tpr_at_same_threshold_0",
            "higher_cell_accuracy",
            "higher_auc",
            "lower_position_mae",
        ],
        "provisional_fp32_winner": ranked[0]["candidate"],
        "final_selection_pending": "INT8 calibration comparison",
        "candidates": records,
        "ranking": [record["candidate"] for record in ranked],
    }
    output_path = ROOT / args.output
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Validation-only provisional winner: {ranked[0]['candidate']}")
    print(f"기록: {output_path}")


if __name__ == "__main__":
    main()
