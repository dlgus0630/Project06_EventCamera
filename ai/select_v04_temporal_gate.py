#!/usr/bin/env python3
"""Select N/R on fresh contiguous Validation sequences, never external Test."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from temporal_gate_eval import (
    apply_gate,
    build_selected_quantization,
    infer_sequence_root,
    score_metrics,
)
from v04_retrain_contract import (
    GATE_VALIDATION_DIRECTORY,
    GATE_VALIDATION_SESSIONS,
    ROOT,
)


def verify_validation_sequences() -> None:
    actual = {
        path.name
        for path in GATE_VALIDATION_DIRECTORY.iterdir()
        if path.is_dir()
    }
    expected = set(GATE_VALIDATION_SESSIONS)
    if actual != expected:
        raise RuntimeError(
            f"Gate Validation Session 불일치: missing={sorted(expected-actual)}, "
            f"unexpected={sorted(actual-expected)}"
        )
    for sequence_id in sorted(expected):
        summary = json.loads(
            (GATE_VALIDATION_DIRECTORY / sequence_id / "sequence_summary.json")
            .read_text(encoding="utf-8")
        )
        if summary.get("model_version") != "model_v04":
            raise RuntimeError(f"{sequence_id}: model_version 불일치")
        if summary.get("training_allowed") is not False:
            raise RuntimeError(f"{sequence_id}: training_allowed는 false여야 합니다.")
        if summary.get("candidate_selection_allowed") is not True:
            raise RuntimeError(
                f"{sequence_id}: candidate_selection_allowed가 true가 아닙니다."
            )
        if int(summary.get("frame_count", 0)) != 90:
            raise RuntimeError(f"{sequence_id}: 90프레임이 아닙니다.")


def main() -> None:
    parser = argparse.ArgumentParser(description="v04 Validation N/R 선택")
    parser.add_argument(
        "--comparison",
        type=Path,
        default=Path("results/v04_candidates/int8_comparison.json"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("results/v04_candidates/temporal_gate_validation.json"),
    )
    parser.add_argument(
        "--candidate",
        help="권장 후보 대신 지정한 후보의 최상위 Calibration 기록을 검증",
    )
    args = parser.parse_args()
    verify_validation_sequences()
    comparison = json.loads((ROOT / args.comparison).read_text(encoding="utf-8"))
    if args.candidate:
        matching = [
            record
            for record in comparison["records"]
            if record["candidate"] == args.candidate
        ]
        if not matching:
            raise RuntimeError(f"INT8 비교 기록에 후보가 없습니다: {args.candidate}")
        chosen = min(
            matching,
            key=lambda record: (
                record["selected_threshold"]["fpr"],
                -record["selected_threshold"]["tpr"],
                -record["int8_cell_accuracy"],
            ),
        )
        checkpoint = ROOT / str(chosen["checkpoint"])
        split = ROOT / str(chosen["split_manifest"])
        mode = str(chosen["calibration_mode"])
        score_th = int(chosen["selected_threshold"]["score_th"])
    else:
        checkpoint = ROOT / str(comparison["recommended_checkpoint"])
        split = ROOT / str(comparison["recommended_split_manifest"])
        mode = str(comparison["recommended_calibration_mode"])
        score_th = int(comparison["recommended_score_th"])
    quantization = build_selected_quantization(checkpoint, split, mode)
    rows = infer_sequence_root(GATE_VALIDATION_DIRECTORY, quantization)
    score = score_metrics(rows, score_th)
    candidates = [
        apply_gate(rows, score_th, consecutive, radius)
        for consecutive in range(1, 11)
        for radius in range(0, 41, 4)
    ]
    passing = [
        gate
        for gate in candidates
        if gate["no_target_false_sequence_count"] == 0
        and gate["target_acquired_sequence_count"] == 3
        and all(
            frame is not None and frame <= 5
            for frame in gate["first_pass_frames"]
        )
    ]
    selected = (
        min(
            passing,
            key=lambda gate: (
                max(gate["first_pass_frames"]),
                gate["consecutive_frames"],
                gate["radius_px"],
            ),
        )
        if passing
        else None
    )
    payload = {
        "document_id": "MODEL_V04_TEMPORAL_GATE_VALIDATION_001",
        "selection_scope": "fresh_validation_sequences_only",
        "external_test_used": False,
        "checkpoint": str(checkpoint.relative_to(ROOT)),
        "calibration_mode": mode,
        "score_th": score_th,
        "score_metrics": score,
        "status": "PASS" if selected else "FAIL",
        "selected_gate": selected,
        "candidate_count": len(candidates),
        "passing_candidate_count": len(passing),
    }
    output = ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    if selected is None:
        print("[FAIL] Validation에서 요구 조건을 만족하는 N/R이 없습니다.")
        raise SystemExit(2)
    print(
        f"[PASS] SCORE_TH/N/R={score_th}/"
        f"{selected['consecutive_frames']}/{selected['radius_px']}px"
    )
    print(f"기록: {output}")


if __name__ == "__main__":
    main()
