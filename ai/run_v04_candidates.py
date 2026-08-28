#!/usr/bin/env python3
"""Run A/B/C model_v04 candidates without evaluating any Test split."""

from __future__ import annotations

import argparse
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from v04_retrain_contract import (
    EXISTING_NO_TARGET_DIRECTORY,
    EXISTING_TARGET_DIRECTORY,
    NO_TARGET_DIRECTORY,
    ROOT,
    TARGET_DIRECTORY,
    V03_CHECKPOINT,
    verify_external_lock,
)
from verify_v04_dataset import verify_complete_dataset


@dataclass(frozen=True)
class Candidate:
    name: str
    freeze_backbone: bool
    learning_rate: float
    score_weight: float
    negative_margin: float
    selection_auc_weight: float
    localization_weight: float = 1.0
    augment_train_d4: bool = False
    init_checkpoint: str = "weights/tiny_cnn_fp32_model_v03.pt"
    hard_negative_top_fraction: float = 0.0
    hard_negative_repeats: int = 1


CANDIDATES = (
    Candidate("candidate_a", True, 2e-4, 2.0, 0.5, 1.0),
    Candidate("candidate_b", False, 1e-4, 2.0, 0.5, 1.0),
    Candidate("candidate_c", False, 5e-5, 4.0, 1.0, 2.0),
    # A/B/C는 요청서의 최소 비교군 그대로 유지한다. 추가 D는 위치 손실의
    # 상대 가중치를 높이고 v03에서 효과가 검증된 D4 증강을 되살려,
    # Hard Negative 학습 중 표적 위치 표현이 무너지는 현상을 줄인다.
    Candidate("candidate_d", False, 5e-5, 2.0, 0.5, 1.0, 8.0, True),
    # E는 B에서 얻은 Hard Negative 표현을 유지하면서 위치 표현을 복구하는
    # 2단계 fine-tuning 후보다. 구조와 Dataset split은 그대로 유지한다.
    Candidate(
        "candidate_e",
        False,
        2e-5,
        0.5,
        0.5,
        1.0,
        8.0,
        True,
        "weights/v04_candidates/candidate_b.pt",
    ),
    # F는 B가 가장 높은 점수를 준 Train 무표적 상위 50%를 3회 반복해
    # Validation/Test 누수 없이 오검출 억제에 집중한다.
    Candidate(
        "candidate_f",
        False,
        2e-5,
        2.0,
        0.5,
        1.0,
        2.0,
        False,
        "weights/v04_candidates/candidate_b.pt",
        0.5,
        3,
    ),
)


def command_for(candidate: Candidate) -> list[str]:
    result_dir = Path("results/v04_candidates")
    weight_dir = Path("weights/v04_candidates")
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
        candidate.init_checkpoint,
        "--loss",
        "hybrid",
        "--localization-weight",
        str(candidate.localization_weight),
        "--score-weight",
        str(candidate.score_weight),
        "--positive-margin",
        "1",
        "--negative-margin",
        str(candidate.negative_margin),
        "--selection-auc-weight",
        str(candidate.selection_auc_weight),
        "--learning-rate",
        str(candidate.learning_rate),
        "--hard-negative-top-fraction",
        str(candidate.hard_negative_top_fraction),
        "--hard-negative-repeats",
        str(candidate.hard_negative_repeats),
        "--epochs",
        "200",
        "--patience",
        "50",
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
        "--require-target-positive-argmax",
        "--balance-train-classes",
        "--no-evaluate-test",
        "--freeze-backbone" if candidate.freeze_backbone else "--no-freeze-backbone",
        "--output-model",
        str(weight_dir / f"{candidate.name}.pt"),
        "--split-manifest",
        str(result_dir / f"{candidate.name}_split.json"),
        "--history-output",
        str(result_dir / f"{candidate.name}_history.json"),
        "--report-output",
        str(result_dir / f"{candidate.name}_report.md"),
    ]
    if candidate.augment_train_d4:
        command.append("--augment-train-d4")
    return command


def main() -> None:
    parser = argparse.ArgumentParser(description="model_v04 후보 A/B/C 실행")
    parser.add_argument(
        "--candidate",
        choices=("all", *(candidate.name for candidate in CANDIDATES)),
        default="all",
    )
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    verify_external_lock()
    if not args.dry_run:
        verify_complete_dataset()
    selected = [
        candidate
        for candidate in CANDIDATES
        if args.candidate in {"all", candidate.name}
    ]
    for candidate in selected:
        command = command_for(candidate)
        print(
            f"[{candidate.name}] freeze={candidate.freeze_backbone} "
            f"lr={candidate.learning_rate:g} score_weight={candidate.score_weight:g} "
            f"negative_margin={candidate.negative_margin:g} "
            f"auc_weight={candidate.selection_auc_weight:g} "
            f"localization_weight={candidate.localization_weight:g} "
            f"d4={candidate.augment_train_d4} "
            f"init={candidate.init_checkpoint} "
            f"hard_negative_top={candidate.hard_negative_top_fraction:g} "
            f"hard_negative_repeats={candidate.hard_negative_repeats}"
        )
        if args.dry_run:
            print(" ".join(command))
            continue
        subprocess.run(command, cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
