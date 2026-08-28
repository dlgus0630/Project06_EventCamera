#!/usr/bin/env python3
"""Collect pre-approval relaxed (ratio 0.03, d<=3) target samples for A's V05 gate request.

A_TO_B_V05_TRAINING_GATE_APPROVAL_001 §2는 d>=2를 아직 승인하지 않았다.
이 수집기가 만드는 데이터는 A에게 보낼 승인 요청의 근거를 측정하기 위한
사전 실험 전용이며, 승인 전에는 납품 후보 학습이나 model_v04 정본 weight
승격에 사용하지 않는다.  strict(d=0)/relaxed-d1(d=1) 정본 데이터와 섞이지
않도록 별도 디렉터리에 저장하고, 별도 Session ID를 쓴다.

# 왜 min-target-event-ratio를 0.10에서 0.03으로 내렸는가 (실측 근거)
# 연속 Validation 267 Frame을 같은 영상으로 재판정한 결과, 빠른 동작(fast)
# Frame을 막는 진짜 병목은 거리(d)가 아니라 target/active event 비율이었다.
#   ratio 0.10 + d=0      : fast 0/11 통과, 전체   7/267
#   ratio 0.03 + d=0      : fast 0/11 통과, 전체  29/267
#   ratio 0.10 + d<=3     : fast 0/11 통과, 전체  12/267
#   ratio 0.03 + d<=3     : fast 10/11 통과, 전체 183/267
# 즉 ratio만 완화하거나 거리만 완화하면 fast는 여전히 0/11이고, 둘을 같이
# 완화해야 fast가 살아난다. 그래서 ratio는 0.03, 거리는 0~3으로 함께 연다.
# 나머지 촬영 파라미터(threshold 8, target-val-min 80, area 250~12000,
# active 8~1200, target-positive 4, target-event 8)는 공정 비교를 위해
# collect_v04_relaxed_d1.py와 동일하게 유지한다.
"""

from __future__ import annotations

import argparse
import subprocess
import sys

from v04_retrain_contract import (
    COLLECTION_VERSION,
    PREAPPROVAL_D3_SESSION,
    PREAPPROVAL_D3_TARGET_DIRECTORY,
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
        str(PREAPPROVAL_D3_TARGET_DIRECTORY),
        "--collection-version",
        COLLECTION_VERSION,
        "--session-id",
        PREAPPROVAL_D3_SESSION.session_id,
        "--capture-split",
        "train",
        "--environment-note",
        PREAPPROVAL_D3_SESSION.condition,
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
        str(PREAPPROVAL_D3_SESSION.save_cooldown_frames),
        "--min-active-pixels",
        "8",
        "--max-active-pixels",
        "1200",
        "--min-target-positive-pixels",
        "4",
        "--min-target-event-pixels",
        "8",
        "--min-target-event-ratio",
        # 0.10 -> 0.03: 위 실측 표대로 fast Frame을 막던 실제 병목.
        "0.03",
        "--no-require-target-positive-argmax",
        "--min-positive-argmax-distance",
        # 2 -> 0: 거리 0~3을 모두 저장한다(ratio 완화와 함께여야 fast가 통과).
        "0",
        "--max-positive-argmax-distance",
        "3",
    ]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="A 미승인 조건(ratio 0.03, d<=3) 사전 실험 균형 촬영 (승인 요청 근거용)"
    )
    parser.add_argument("--device", type=int, default=2)
    parser.add_argument("--samples-per-cell", type=int, default=8)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.samples_per_cell <= 16:
        parser.error("--samples-per-cell은 1~16이어야 합니다.")

    lock = verify_external_lock()
    if int(lock["sample_count"]) != 540:
        raise RuntimeError("잠긴 외부 Test 수가 540개가 아닙니다.")
    command = build_command(args.device, args.samples_per_cell)
    print("[LOCKED] 외부 Test 540개: 실행/학습/보정 사용 0건")
    print(
        "[PRE-APPROVAL] A 미승인 조건(ratio 0.03, d<=3) 사전 실험. "
        "승인 전 납품 사용 금지"
    )
    print(
        "[CAPTURE] pre-approval relaxed "
        "(0 <= Chebyshev distance <= 3, target/active ratio >= 0.03)"
    )
    print(
        f"[TARGET] 64 Cell x {args.samples_per_cell} = "
        f"{64 * args.samples_per_cell} samples"
    )
    print(
        "[RULE] 실측(267 Frame): ratio 0.10+d=0 fast 0/11, ratio 0.03+d=0 "
        "fast 0/11, ratio 0.10+d<=3 fast 0/11, ratio 0.03+d<=3 fast 10/11"
    )
    print(
        "[ISOLATION] 저장 경로: "
        f"{PREAPPROVAL_D3_TARGET_DIRECTORY} (기존 strict/d1 데이터와 분리)"
    )
    if args.dry_run:
        print(" ".join(command))
        return
    subprocess.run(command, cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
