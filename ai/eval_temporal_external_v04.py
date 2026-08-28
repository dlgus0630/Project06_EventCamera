#!/usr/bin/env python3
"""Run the locked 540-frame external Test exactly once on final model_v04."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from temporal_gate_eval import (
    apply_gate,
    build_selected_quantization,
    infer_sequence_root,
    score_metrics,
)
from v04_retrain_contract import (
    EXTERNAL_SEQUENCE_DIRECTORY,
    ROOT,
    verify_external_lock,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="model_v04 외부 540 최종 평가")
    parser.add_argument(
        "--checkpoint",
        type=Path,
        default=Path("weights/tiny_cnn_fp32_model_v04.pt"),
    )
    parser.add_argument(
        "--split-manifest",
        type=Path,
        default=Path("results/model_v04_split.json"),
    )
    parser.add_argument(
        "--score-calibration",
        type=Path,
        default=Path("results/model_v04_score_th_calibration.json"),
    )
    parser.add_argument(
        "--strict-int8",
        type=Path,
        default=Path("results/model_v04_int8_accuracy.json"),
    )
    parser.add_argument(
        "--json-output",
        type=Path,
        default=Path("results/model_v04_temporal_external_eval.json"),
    )
    parser.add_argument(
        "--csv-output",
        type=Path,
        default=Path("results/model_v04_temporal_external_eval.csv"),
    )
    parser.add_argument("--confirm-final", action="store_true")
    args = parser.parse_args()
    if not args.confirm_final:
        parser.error(
            "이 명령은 외부 Test를 소비합니다. Validation 선택과 strict Test가 "
            "끝났을 때만 --confirm-final을 추가하세요."
        )
    for output in (args.json_output, args.csv_output):
        if output.exists():
            raise FileExistsError(
                f"외부 Test 재실행을 막기 위해 기존 결과를 덮어쓰지 않습니다: {output}"
            )
    lock = verify_external_lock()
    checkpoint_path = ROOT / args.checkpoint
    split_path = ROOT / args.split_manifest
    calibration_path = ROOT / args.score_calibration
    strict_int8_path = ROOT / args.strict_int8
    split = json.loads(split_path.read_text(encoding="utf-8"))
    calibration = json.loads(calibration_path.read_text(encoding="utf-8"))
    strict_int8 = json.loads(strict_int8_path.read_text(encoding="utf-8"))
    if split.get("test_status") != "EVALUATED_ONCE_FINAL":
        raise RuntimeError("strict FP32 Test가 최종 1회 평가 상태가 아닙니다.")
    mode = str(split["calibration_mode"])
    score_th = int(split["validation_selected_score_th"])
    gate = split["validation_selected_gate"]
    if calibration.get("evaluation_split") != "validation":
        raise RuntimeError("SCORE_TH는 Validation에서 고정해야 합니다.")
    selected_score = calibration["threshold_metrics"]["selected_validation"]
    if int(selected_score["score_th"]) != score_th:
        raise RuntimeError("Calibration SCORE_TH와 Split 고정값이 다릅니다.")
    if calibration.get("quantization_calibration_split") != mode:
        raise RuntimeError("Calibration mode가 Split 고정값과 다릅니다.")
    if strict_int8.get("split") != "test":
        raise RuntimeError("INT8 Accuracy가 strict Test 결과가 아닙니다.")
    strict_pass = (
        float(strict_int8["int8_cell_accuracy"]) >= 0.95
        and float(strict_int8["int8_target_mean_mae_px"]) <= 1.0
        and float(strict_int8["fp32_int8_cell_agreement"]) >= 0.97
        and float(strict_int8["fp32_to_int8_accuracy_drop"]) <= 0.02
    )
    if not strict_pass:
        raise RuntimeError(
            "strict INT8 필수 기준을 통과하지 않아 외부 Test를 실행하지 않습니다."
        )
    quantization = build_selected_quantization(
        checkpoint_path,
        split_path,
        mode,
    )
    rows = infer_sequence_root(EXTERNAL_SEQUENCE_DIRECTORY, quantization)
    if len(rows) != int(lock["sample_count"]):
        raise RuntimeError(
            f"외부 Test Frame 수 불일치: {len(rows)}/{lock['sample_count']}"
        )
    actual_sequences = {str(row["sequence_id"]) for row in rows}
    if actual_sequences != set(lock["sequence_ids"]):
        raise RuntimeError("외부 Test Sequence ID가 Lock과 다릅니다.")
    metrics = score_metrics(rows, score_th)
    gate_result = apply_gate(
        rows,
        score_th,
        int(gate["consecutive_frames"]),
        int(gate["radius_px"]),
    )
    frame_pass = (
        metrics["score_auc"] >= 0.95
        and metrics["target_true_positive_count"] >= 257
        and metrics["no_target_false_positive_count"] <= 2
        and metrics["target_cell_accuracy"] >= 0.90
        and metrics["position_error_median_px"] <= 4
        and metrics["position_error_p95_px"] <= 8
    )
    gate_pass = (
        gate_result["no_target_false_sequence_count"] == 0
        and gate_result["target_acquired_sequence_count"] == 3
        and all(
            frame is not None and frame <= 5
            for frame in gate_result["first_pass_frames"]
        )
    )
    payload = {
        "document_id": "MODEL_V04_TEMPORAL_EXTERNAL_EVAL_001",
        "external_lock": str(
            Path("results/model_v04_external_test_lock.json")
        ),
        "external_archive_sha256": lock["archive"]["sha256"],
        "checkpoint": str(args.checkpoint),
        "split_manifest": str(args.split_manifest),
        "calibration_mode": mode,
        "score_th": score_th,
        "score_metrics": metrics,
        "gate": gate_result,
        "frame_metrics_pass": frame_pass,
        "gate_metrics_pass": gate_pass,
        "status": "PASS" if frame_pass and gate_pass else "FAIL",
        "evaluation_count": 1,
        "frames": rows,
    }
    args.json_output.parent.mkdir(parents=True, exist_ok=True)
    args.json_output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    fieldnames = sorted(
        {key for row in rows for key in row} | {"target_valid"}
    )
    with args.csv_output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    **row,
                    "target_valid": int(row["target_score"]) > score_th,
                }
            )
    print(
        f"[{payload['status']}] external AUC={metrics['score_auc']:.6f} "
        f"TPR/FPR={metrics['tpr']:.6f}/{metrics['fpr']:.6f} "
        f"Cell={metrics['target_cell_accuracy']:.6f}"
    )
    print(f"JSON: {args.json_output}")
    print(f"CSV: {args.csv_output}")
    if payload["status"] != "PASS":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
