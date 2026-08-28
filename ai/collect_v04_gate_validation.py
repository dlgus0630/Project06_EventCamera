#!/usr/bin/env python3
"""Collect fresh contiguous Validation sequences used only to choose N/R."""

from __future__ import annotations

import argparse
import subprocess
import sys

from v04_retrain_contract import (
    COLLECTION_VERSION,
    GATE_VALIDATION_DIRECTORY,
    GATE_VALIDATION_SESSIONS,
    ROOT,
    verify_external_lock,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="v04 시간축 Gate Validation 촬영")
    parser.add_argument("sequence_id", choices=tuple(GATE_VALIDATION_SESSIONS))
    parser.add_argument("--device", type=int, default=2)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--confirm-reinstalled", action="store_true")
    args = parser.parse_args()
    if not args.confirm_reinstalled and not args.dry_run:
        parser.error(
            "Gate Validation은 Train과 다른 시간·재설치 조건이어야 합니다. "
            "조건을 만든 뒤 --confirm-reinstalled를 추가하세요."
        )
    verify_external_lock()
    kind, condition = GATE_VALIDATION_SESSIONS[args.sequence_id]
    command = [
        sys.executable,
        "ai/collect_temporal_sequences.py",
        "--kind",
        kind,
        "--sequence-id",
        args.sequence_id,
        "--frames",
        "90",
        "--output-root",
        str(GATE_VALIDATION_DIRECTORY),
        "--device",
        str(args.device),
        "--capture-split",
        "validation",
        "--collection-version",
        COLLECTION_VERSION,
        "--model-version",
        "model_v04",
        "--target-val-min",
        "80",
        "--target-min-area",
        "250",
        "--target-max-area",
        "12000",
        "--candidate-selection-allowed",
        "--environment-note",
        condition,
    ]
    print(f"Gate Validation: {args.sequence_id} ({kind})")
    print(f"조건: {condition}")
    if args.dry_run:
        print(" ".join(command))
        return
    subprocess.run(command, cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
