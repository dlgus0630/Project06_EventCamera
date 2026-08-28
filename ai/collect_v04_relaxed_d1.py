#!/usr/bin/env python3
"""Collect training-only d=1 target samples approved by A's V05 gate."""

from __future__ import annotations

import argparse
import subprocess
import sys

from v04_retrain_contract import (
    COLLECTION_VERSION,
    RELAXED_D1_SESSION,
    RELAXED_D1_TARGET_DIRECTORY,
    ROOT,
    verify_external_lock,
)


def build_command(device: int, samples_per_cell: int) -> list[str]:
    return [
        sys.executable,
        "ai/dataset.py",
        "--mode",
        "collect",
        "--device",
        str(device),
        "--output-dir",
        str(RELAXED_D1_TARGET_DIRECTORY),
        "--collection-version",
        COLLECTION_VERSION,
        "--session-id",
        RELAXED_D1_SESSION.session_id,
        "--capture-split",
        "train",
        "--environment-note",
        RELAXED_D1_SESSION.condition,
        "--auto-save",
        "--wait-for-start",
        "--threshold",
        "8",
        "--target-val-min",
        "80",
        "--target-min-area",
        "250",
        "--target-max-area",
        "12000",
        "--samples-per-cell",
        str(samples_per_cell),
        "--save-cooldown-frames",
        str(RELAXED_D1_SESSION.save_cooldown_frames),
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
        "--no-require-target-positive-argmax",
        "--min-positive-argmax-distance",
        "1",
        "--max-positive-argmax-distance",
        "1",
    ]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="A 승인 training-only relaxed-d1 균형 촬영"
    )
    parser.add_argument("--device", type=int, default=2)
    parser.add_argument("--samples-per-cell", type=int, default=4)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.samples_per_cell <= 16:
        parser.error("--samples-per-cell은 1~16이어야 합니다.")

    lock = verify_external_lock()
    if int(lock["sample_count"]) != 540:
        raise RuntimeError("잠긴 외부 Test 수가 540개가 아닙니다.")
    command = build_command(args.device, args.samples_per_cell)
    print("[LOCKED] 외부 Test 540개: 실행/학습/보정 사용 0건")
    print("[CAPTURE] training-only relaxed-d1 (Chebyshev distance == 1)")
    print(
        f"[TARGET] 64 Cell x {args.samples_per_cell} = "
        f"{64 * args.samples_per_cell} samples"
    )
    print("[RULE] d=0은 기존 strict 사용, d=1만 새 저장, d>=2 저장 금지")
    if args.dry_run:
        print(" ".join(command))
        return
    subprocess.run(command, cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
