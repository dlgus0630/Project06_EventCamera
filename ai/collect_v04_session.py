#!/usr/bin/env python3
"""Launch one v04 capture session with A-requested settings fixed in code."""

from __future__ import annotations

import argparse
import subprocess
import sys

from v04_retrain_contract import (
    COLLECTION_VERSION,
    NO_TARGET_DIRECTORY,
    SESSION_BY_ID,
    TARGET_DIRECTORY,
    validation_session,
    verify_external_lock,
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="model_v04 Train/Validation 고정 Session 촬영 실행기"
    )
    parser.add_argument("session_id", choices=tuple(SESSION_BY_ID))
    parser.add_argument("--device", type=int, default=2)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--confirm-reinstalled",
        action="store_true",
        help="Validation 촬영 전 카메라/촬영판 재설치와 시간 분리를 확인",
    )
    args = parser.parse_args()
    spec = SESSION_BY_ID[args.session_id]
    if validation_session(spec) and not args.confirm_reinstalled:
        parser.error(
            "Validation은 Train과 다른 시간·재설치 조건이어야 합니다. "
            "조건을 실제로 만든 뒤 --confirm-reinstalled를 추가하세요."
        )
    verify_external_lock()

    output_directory = (
        TARGET_DIRECTORY if spec.kind == "target" else NO_TARGET_DIRECTORY
    )
    command = [
        sys.executable,
        "ai/dataset.py",
        "--mode",
        "collect" if spec.kind == "target" else "collect-no-target",
        "--device",
        str(args.device),
        "--output-dir",
        str(output_directory),
        "--collection-version",
        COLLECTION_VERSION,
        "--session-id",
        spec.session_id,
        "--capture-split",
        spec.split,
        "--environment-note",
        spec.condition,
        "--auto-save",
        "--threshold",
        "8",
        "--target-val-min",
        "80",
        "--target-min-area",
        "250",
        "--target-max-area",
        "12000",
        "--save-cooldown-frames",
        str(spec.save_cooldown_frames),
        "--wait-for-start",
    ]
    if spec.kind == "target":
        command.extend(
            [
                "--samples-per-cell",
                str(spec.minimum_per_cell),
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
            ]
        )
    else:
        command.extend(
            [
                "--max-samples",
                str(spec.minimum_samples),
                "--min-active-pixels",
                "8",
                "--max-active-pixels",
                "1800",
            ]
        )
    print(f"Session: {spec.session_id} ({spec.kind}/{spec.split})")
    print(f"목표: {spec.minimum_samples} Sample")
    print(f"조건: {spec.condition}")
    if args.dry_run:
        print(" ".join(command))
        return
    subprocess.run(command, check=True)


if __name__ == "__main__":
    main()
