#!/usr/bin/env python3
"""Run strict-d0 versus strict+d1 training with identical conditions."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from v04_retrain_contract import (
    EXISTING_NO_TARGET_DIRECTORY,
    EXISTING_TARGET_DIRECTORY,
    NO_TARGET_DIRECTORY,
    RELAXED_D1_TARGET_DIRECTORY,
    ROOT,
    TARGET_DIRECTORY,
    verify_external_lock,
)
from verify_v04_dataset import verify_complete_dataset
from verify_v04_relaxed_d1 import verify_dataset


RESULT_DIRECTORY = Path("results/v05_relaxed_d1_ablation")
WEIGHT_DIRECTORY = Path("weights/v05_relaxed_d1_ablation")
ARTIFACT_NAMES = {
    "strict_baseline": "strict_baseline_bal",
    "relaxed_d1": "relaxed_d1_bal300",
}


def command_for(experiment: str) -> list[str]:
    if experiment not in ARTIFACT_NAMES:
        raise ValueError(f"알 수 없는 실험: {experiment}")
    artifact_name = ARTIFACT_NAMES[experiment]
    command = [
        sys.executable,
        "ai/train.py",
        "--dataset-dir",
        str(EXISTING_TARGET_DIRECTORY.relative_to(ROOT)),
        "--additional-dataset-dir",
        str(TARGET_DIRECTORY.relative_to(ROOT)),
        "--no-target-dir",
        str(EXISTING_NO_TARGET_DIRECTORY.relative_to(ROOT)),
        "--additional-no-target-dir",
        str(NO_TARGET_DIRECTORY.relative_to(ROOT)),
        "--init-checkpoint",
        "weights/v04_candidates/candidate_b.pt",
        "--loss",
        "hybrid",
        "--localization-weight",
        "8",
        "--score-weight",
        "4",
        "--positive-margin",
        "1",
        "--negative-margin",
        "0.5",
        "--selection-auc-weight",
        "1",
        "--learning-rate",
        "0.00002",
        "--epochs",
        "300",
        "--patience",
        "300",
        "--seed",
        "42",
        "--split-strategy",
        "session",
        "--samples-per-cell",
        "0",
        "--min-active-pixels",
        "8",
        "--max-active-pixels",
        "1200",
        "--min-target-positive-pixels",
        "4",
        "--min-target-event-pixels",
        "8",
        "--min-target-event-ratio",
        "0.10",
        "--balance-train-classes",
        "--no-evaluate-test",
        "--no-freeze-backbone",
        "--augment-train-d4",
        "--output-model",
        str(WEIGHT_DIRECTORY / f"{artifact_name}.pt"),
        "--split-manifest",
        str(RESULT_DIRECTORY / f"{artifact_name}_split.json"),
        "--history-output",
        str(RESULT_DIRECTORY / f"{artifact_name}_history.json"),
        "--report-output",
        str(RESULT_DIRECTORY / f"{artifact_name}_report.md"),
    ]
    if experiment == "strict_baseline":
        command.extend(
            [
                "--require-target-positive-argmax",
                "--max-train-positive-argmax-distance",
                "0",
            ]
        )
    else:
        command.extend(
            [
                "--additional-dataset-dir",
                str(RELAXED_D1_TARGET_DIRECTORY.relative_to(ROOT)),
                "--no-require-target-positive-argmax",
                "--max-train-positive-argmax-distance",
                "1",
            ]
        )
    return command


def main() -> None:
    parser = argparse.ArgumentParser(description="V05 strict/d1 공정 비교 학습")
    parser.add_argument(
        "--experiment",
        choices=("both", "strict_baseline", "relaxed_d1"),
        default="both",
    )
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    lock = verify_external_lock()
    if int(lock["sample_count"]) != 540:
        raise RuntimeError("잠긴 외부 Test 수가 540개가 아닙니다.")
    if not args.dry_run:
        verify_complete_dataset()
        if args.experiment in {"both", "relaxed_d1"}:
            verify_dataset(require_complete=True)
    experiments = (
        ("strict_baseline", "relaxed_d1")
        if args.experiment == "both"
        else (args.experiment,)
    )
    for experiment in experiments:
        command = command_for(experiment)
        print(
            f"[{experiment}] seed=42 / init=candidate_b / lr=2e-5 / "
            "loc=8 / score=4 / epochs=300 / D4=True / Test=NOT_EVALUATED"
        )
        if args.dry_run:
            print(" ".join(command))
            continue
        subprocess.run(command, cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
