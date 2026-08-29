#!/usr/bin/env python3
"""Compare V05 strict and relaxed-d1 candidates on Validation only."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import torch

from compare_v04_int8_calibration import auc_probability, evaluate_choice
from dataset import (
    HEATMAP_CELL_SIZE,
    HEATMAP_WIDTH,
    inspect_dataset_directory,
    inspect_no_target_directory,
    motion_speed_bin,
)
from export_b_delivery import (
    build_quantization,
    build_result_summary,
    load_model,
    run_integer_inference,
)
from train import INPUT_NORMALIZATION
from v04_retrain_contract import (
    EXISTING_NO_TARGET_DIRECTORY,
    EXISTING_TARGET_DIRECTORY,
    GATE_VALIDATION_DIRECTORY,
    NO_TARGET_DIRECTORY,
    RELAXED_D1_TARGET_DIRECTORY,
    ROOT,
    TARGET_DIRECTORY,
    assert_external_sessions_absent,
    manifest_samples,
    sample_path_index,
    sha256_file,
    verify_external_lock,
)
from verify_v04_dataset import verify_complete_dataset
from verify_v04_relaxed_d1 import verify_dataset


EXPERIMENTS = ("strict_baseline", "relaxed_d1")
ARTIFACT_NAMES = {
    "strict_baseline": "strict_baseline_bal",
    "relaxed_d1": "relaxed_d1_bal300",
}
RESULT_DIRECTORY = ROOT / "results/v05_relaxed_d1_ablation"
WEIGHT_DIRECTORY = ROOT / "weights/v05_relaxed_d1_ablation"
DEFAULT_OUTPUT = RESULT_DIRECTORY / "validation_int8_diagnostic_rebuild.json"
DEFAULT_REPORT = RESULT_DIRECTORY / "validation_int8_diagnostic_rebuild.md"


def load_all_samples():
    targets = []
    no_targets = []
    for directory in (
        EXISTING_TARGET_DIRECTORY,
        TARGET_DIRECTORY,
        RELAXED_D1_TARGET_DIRECTORY,
    ):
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


def evaluate_contiguous_validation(
    checkpoint_path: Path,
    split: dict[str, object],
    targets,
    no_targets,
    score_th: int,
) -> dict[str, object]:
    """Evaluate the separate 3+3 contiguous Validation sequences by speed."""
    _, model = load_model(checkpoint_path)
    target_by_path = sample_path_index(targets)
    no_target_by_path = sample_path_index(no_targets)
    calibration = manifest_samples(
        target_by_path,
        split["splits"]["train"],
        "Contiguous Validation calibration target",
    )
    calibration.extend(
        manifest_samples(
            no_target_by_path,
            split["no_target_splits"]["train"],
            "Contiguous Validation calibration no-target",
        )
    )
    quantization = build_quantization(model, calibration)
    target_directories = sorted(GATE_VALIDATION_DIRECTORY.glob("v04_gate_val_tgt_*"))
    no_target_directories = sorted(GATE_VALIDATION_DIRECTORY.glob("v04_gate_val_nt_*"))
    if len(target_directories) != 3 or len(no_target_directories) != 3:
        raise RuntimeError("연속 Validation 3 target + 3 no-target 구성이 아닙니다.")

    speed_accumulators = {
        speed: {
            "sample_count": 0,
            "fp32_hits": 0,
            "int8_hits": 0,
            "fp32_mean_axis_errors_px": [],
            "int8_mean_axis_errors_px": [],
        }
        for speed in ("slow", "medium", "fast")
    }
    target_scores: list[int] = []
    no_target_scores: list[int] = []
    for directory in target_directories:
        summary = json.loads(
            (directory / "sequence_summary.json").read_text(encoding="utf-8")
        )
        if summary.get("training_allowed") is not False:
            raise RuntimeError(f"연속 Validation training_allowed 오류: {directory}")
        previous_xy: tuple[int, int] | None = None
        sample_paths = sorted(directory.glob("sample_*.npz"))
        if len(sample_paths) != 90:
            raise RuntimeError(f"연속 target Validation은 90 Frame이어야 합니다: {directory}")
        for path in sample_paths:
            with np.load(path, allow_pickle=False) as payload:
                tensor = payload["input_tensor"]
                tensor_xy = tuple(int(value) for value in payload["tensor_xy"])
                heatmap_xy = tuple(int(value) for value in payload["heatmap_xy"])
                target_xy = tuple(int(value) for value in payload["target_xy"])
                if str(payload["capture_split"].item()) != "validation":
                    raise RuntimeError(f"연속 target Split 오류: {path}")
            speed_value = 0.0
            if previous_xy is not None:
                speed_value = float(
                    max(
                        abs(tensor_xy[0] - previous_xy[0]),
                        abs(tensor_xy[1] - previous_xy[1]),
                    )
                )
            speed = motion_speed_bin(speed_value)
            previous_xy = tensor_xy
            result = build_result_summary(
                run_integer_inference(tensor, quantization)["conv4"]
            )
            target_scores.append(int(result["target_score"]))
            int8_hit = (result["heatmap_x"], result["heatmap_y"]) == heatmap_xy
            int8_mae = (
                abs(result["target_x"] - target_xy[0])
                + abs(result["target_y"] - target_xy[1])
            ) / 2.0
            chw = np.transpose(tensor, (2, 0, 1)).astype(np.float32)
            chw /= INPUT_NORMALIZATION
            with torch.no_grad():
                logits = model(torch.from_numpy(chw).unsqueeze(0))
            flat = int(torch.argmax(logits.reshape(-1)).item())
            fp32_y, fp32_x = divmod(flat, HEATMAP_WIDTH)
            fp32_hit = (fp32_x, fp32_y) == heatmap_xy
            fp32_target_x = fp32_x * HEATMAP_CELL_SIZE + HEATMAP_CELL_SIZE // 2
            fp32_target_y = fp32_y * HEATMAP_CELL_SIZE + HEATMAP_CELL_SIZE // 2
            fp32_mae = (
                abs(fp32_target_x - target_xy[0])
                + abs(fp32_target_y - target_xy[1])
            ) / 2.0
            accumulator = speed_accumulators[speed]
            accumulator["sample_count"] += 1
            accumulator["fp32_hits"] += int(fp32_hit)
            accumulator["int8_hits"] += int(int8_hit)
            accumulator["fp32_mean_axis_errors_px"].append(fp32_mae)
            accumulator["int8_mean_axis_errors_px"].append(int8_mae)

    for directory in no_target_directories:
        summary = json.loads(
            (directory / "sequence_summary.json").read_text(encoding="utf-8")
        )
        if summary.get("training_allowed") is not False:
            raise RuntimeError(f"연속 Validation training_allowed 오류: {directory}")
        sample_paths = sorted(directory.glob("sample_*.npz"))
        if len(sample_paths) != 90:
            raise RuntimeError(f"연속 no-target Validation은 90 Frame이어야 합니다: {directory}")
        for path in sample_paths:
            with np.load(path, allow_pickle=False) as payload:
                tensor = payload["input_tensor"]
                if str(payload["capture_split"].item()) != "validation":
                    raise RuntimeError(f"연속 no-target Split 오류: {path}")
            result = build_result_summary(
                run_integer_inference(tensor, quantization)["conv4"]
            )
            no_target_scores.append(int(result["target_score"]))

    speed_metrics = {}
    for speed, accumulator in speed_accumulators.items():
        count = int(accumulator["sample_count"])
        speed_metrics[speed] = {
            "sample_count": count,
            "fp32_cell_accuracy": float(accumulator["fp32_hits"]) / count,
            "int8_cell_accuracy": float(accumulator["int8_hits"]) / count,
            "fp32_target_mean_mae_px": float(
                np.mean(accumulator["fp32_mean_axis_errors_px"])
            ),
            "int8_target_mean_mae_px": float(
                np.mean(accumulator["int8_mean_axis_errors_px"])
            ),
        }
    target_score_array = np.asarray(target_scores, dtype=np.int16)
    no_target_score_array = np.asarray(no_target_scores, dtype=np.int16)
    return {
        "scope": "separate_contiguous_validation_3_target_3_no_target",
        "target_count": len(target_scores),
        "no_target_count": len(no_target_scores),
        "score_th_fixed_from_snapshot_validation": score_th,
        "score_auc": auc_probability(target_scores, no_target_scores),
        "true_positive_rate": float(np.mean(target_score_array > score_th)),
        "false_positive_rate": float(np.mean(no_target_score_array > score_th)),
        "speed_metrics": speed_metrics,
        "external_test_used": False,
    }


def write_report(path: Path, payload: dict[str, object]) -> None:
    baseline = payload["comparison_basis"]["strict_baseline"]
    relaxed = payload["comparison_basis"]["relaxed_d1"]
    rows = []
    for name, record in (("Strict d=0", baseline), ("Strict+d1", relaxed)):
        threshold = record["selected_threshold"]
        rows.append(
            f"| {name} | {record['fp32_cell_accuracy']:.4f} | "
            f"{record['int8_cell_accuracy']:.4f} | "
            f"{record['fp32_int8_cell_agreement']:.4f} | "
            f"{record['score_auc']:.4f} | {threshold['tpr']:.4f} | "
            f"{threshold['fpr']:.4f} | {threshold['score_th']} |"
        )
    speed_rows = []
    for speed in ("slow", "medium", "fast"):
        base_speed = baseline["contiguous_validation"]["speed_metrics"][speed]
        relaxed_speed = relaxed["contiguous_validation"]["speed_metrics"][speed]
        speed_rows.append(
            f"| {speed} | {base_speed['sample_count']} | "
            f"{base_speed['fp32_cell_accuracy']:.4f} | "
            f"{base_speed['fp32_target_mean_mae_px']:.3f} | "
            f"{relaxed_speed['fp32_cell_accuracy']:.4f} | "
            f"{relaxed_speed['fp32_target_mean_mae_px']:.3f} |"
        )
    report = f"""# B → A V05 Relaxed-d1 결과 #001

## 실행 범위

- 승인 문서: `A_TO_B_V05_TRAINING_GATE_APPROVAL_001`
- 비교: strict `d=0` vs Train-only strict + relaxed `d=1`
- 동일 조건: seed `42`, 동일 초기 checkpoint·loss·learning rate·D4 증강
- Validation/Test Gate 완화: `0건`
- 외부 Test 540개 실행/학습/보정 사용: `0건`
- `d>=2` 학습 사용: `0건`

## 기존 17,616 Frame 재검사 한계

기존 수집기는 품질 Gate를 통과해 저장한 NPZ/Audit만 보존했고 탈락한 원본 Camera
Frame은 저장하지 않았다. 따라서 17,616개 전체를 사후 d=0/d=1/d>=2로 다시 계산할
수 없었다. 저장된 relaxed-d1이 0개여서 승인 문서가 허용한 부족 구간만 새 Train
촬영으로 보완했다.

## Dataset

- Strict Train target: `{payload['dataset']['strict_train_target_count']}`
- Relaxed-d1 Train target: `{payload['dataset']['relaxed_d1_train_target_count']}`
- Relaxed/strict epoch 상한: `{payload['dataset']['relaxed_d1_train_target_count']} <= {payload['dataset']['strict_train_target_count']}`
- 저장 거리 분포: `d0={payload['dataset']['saved_distance_distribution']['d0']}`, `d1={payload['dataset']['saved_distance_distribution']['d1']}`, `d>=2={payload['dataset']['saved_distance_distribution']['d_ge_2']}`
- Relaxed 속도 분포: `{payload['dataset']['relaxed_speed_distribution']}`
- Gate: target positive `>=4`, target event `>=8`, target/active ratio `>=0.10`, active `8~1200`

## Validation FP32/INT8 및 SCORE_TH

Calibration은 두 실험 모두 같은 규칙인 `target_plus_motion_negative`를 사용했다.

| 실험 | FP32 Cell Acc | INT8 Cell Acc | FP32/INT8 Agreement | AUC | TPR | FPR | SCORE_TH |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
{chr(10).join(rows)}

## 연속 Validation 속도별 FP32 위치 성능

외부 Test와 분리된 Validation-only 연속 시퀀스 3개(표적 270 Frame)를 사용했다.
속도는 64×64 좌표계의 인접 Frame당 이동량이다: slow `<=1`, medium `1~4`, fast `>4`.

| 속도 | Sample | Strict Cell Acc | Strict MAE(px) | Relaxed Cell Acc | Relaxed MAE(px) |
| --- | ---: | ---: | ---: | ---: | ---: |
{chr(10).join(speed_rows)}

- 연속 Validation 속도 분포: `{payload['contiguous_validation_speed_distribution']}`
- Strict 연속 Validation AUC/TPR/FPR: `{baseline['contiguous_validation']['score_auc']:.4f}` / `{baseline['contiguous_validation']['true_positive_rate']:.4f}` / `{baseline['contiguous_validation']['false_positive_rate']:.4f}`
- Relaxed 연속 Validation AUC/TPR/FPR: `{relaxed['contiguous_validation']['score_auc']:.4f}` / `{relaxed['contiguous_validation']['true_positive_rate']:.4f}` / `{relaxed['contiguous_validation']['false_positive_rate']:.4f}`

## 판정

- Relaxed 대비 FPR 악화: `{payload['decision']['relaxed_fpr_worse_than_baseline']}`
- Validation 권고: `{payload['decision']['recommended_experiment']}`
- 사유: {payload['decision']['reason']}
- 외부 Test: **실행 금지 유지**. A 확인 전 실행하지 않는다.
"""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(report, encoding="utf-8")
    temporary.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="V05 종료 후 별도 INT8 진단 재구성(공식 V05 판정에는 미사용)"
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument(
        "--include-int8-diagnostic",
        action="store_true",
        help=(
            "FP32에서 중단한 공식 V05 결과와 분리해 사후 INT8 진단을 실행한다. "
            "외부 Test는 여전히 사용하지 않는다."
        ),
    )
    args = parser.parse_args()
    verify_external_lock()
    if not args.include_int8_diagnostic:
        raise RuntimeError(
            "공식 V05는 FP32 Gate 실패로 INT8를 실행하지 않았습니다. "
            "사후 진단이 정말 필요할 때만 --include-int8-diagnostic을 지정하세요. "
            "출력은 handoff 문서를 덮어쓰지 않습니다."
        )
    verify_complete_dataset()
    relaxed_manifest = verify_dataset(require_complete=True)
    targets, no_targets = load_all_samples()

    records = []
    for experiment in EXPERIMENTS:
        artifact_name = ARTIFACT_NAMES[experiment]
        checkpoint_path = WEIGHT_DIRECTORY / f"{artifact_name}.pt"
        split_path = RESULT_DIRECTORY / f"{artifact_name}_split.json"
        if not checkpoint_path.is_file() or not split_path.is_file():
            raise FileNotFoundError(f"실험 산출물 누락: {experiment}")
        split = json.loads(split_path.read_text(encoding="utf-8"))
        for calibration_mode in ("target_only", "target_plus_motion_negative"):
            metrics = evaluate_choice(
                checkpoint_path,
                split,
                targets,
                no_targets,
                calibration_mode,
            )
            records.append(
                {
                    "experiment": experiment,
                    "checkpoint": checkpoint_path.relative_to(ROOT).as_posix(),
                    "checkpoint_sha256": sha256_file(checkpoint_path),
                    "split_manifest": split_path.relative_to(ROOT).as_posix(),
                    **metrics,
                }
            )

    comparison_basis = {
        experiment: next(
            record
            for record in records
            if record["experiment"] == experiment
            and record["calibration_mode"] == "target_plus_motion_negative"
        )
        for experiment in EXPERIMENTS
    }
    for experiment, record in comparison_basis.items():
        checkpoint_path = ROOT / record["checkpoint"]
        split_path = ROOT / record["split_manifest"]
        split = json.loads(split_path.read_text(encoding="utf-8"))
        record["contiguous_validation"] = evaluate_contiguous_validation(
            checkpoint_path,
            split,
            targets,
            no_targets,
            int(record["selected_threshold"]["score_th"]),
        )
    baseline = comparison_basis["strict_baseline"]
    relaxed = comparison_basis["relaxed_d1"]
    relaxed_fpr_worse = (
        relaxed["selected_threshold"]["fpr"]
        > baseline["selected_threshold"]["fpr"]
    )
    relaxed_localization_improved = (
        relaxed["int8_cell_accuracy"] > baseline["int8_cell_accuracy"]
    )
    relaxed_auc_improved = relaxed["score_auc"] > baseline["score_auc"]
    recommend_relaxed = (
        not relaxed_fpr_worse
        and relaxed_localization_improved
        and relaxed_auc_improved
    )
    decision = {
        "recommended_experiment": (
            "relaxed_d1" if recommend_relaxed else "strict_baseline"
        ),
        "relaxed_fpr_worse_than_baseline": relaxed_fpr_worse,
        "relaxed_int8_cell_accuracy_improved": relaxed_localization_improved,
        "relaxed_auc_improved": relaxed_auc_improved,
        "reason": (
            "relaxed-d1이 FPR을 악화시키지 않으면서 INT8 Cell Accuracy와 AUC를 "
            "모두 개선했다."
            if recommend_relaxed
            else "relaxed-d1이 FPR 비악화·INT8 Cell Accuracy 개선·AUC 개선 조건을 "
            "동시에 만족하지 못했다."
        ),
    }
    payload = {
        "document_id": "B_TO_A_V05_RELAXED_D1_RESULT_001",
        "selection_scope": "validation_only",
        "strict_test_used": False,
        "external_test_540_used": False,
        "external_test_540_executed": False,
        "same_training_conditions": {
            "seed": 42,
            "initial_checkpoint": "weights/v04_candidates/candidate_b.pt",
            "learning_rate": 0.00002,
            "localization_weight": 8.0,
            "score_weight": 4.0,
            "epochs": 300,
            "d4_augmentation": True,
        },
        "dataset": {
            "strict_train_target_count": relaxed_manifest[
                "strict_train_target_count"
            ],
            "relaxed_d1_train_target_count": relaxed_manifest["sample_count"],
            "saved_distance_distribution": {
                "d0": relaxed_manifest["strict_train_target_count"],
                "d1": relaxed_manifest["sample_count"],
                "d_ge_2": 0,
            },
            "relaxed_speed_distribution": relaxed_manifest[
                "speed_distribution"
            ],
            "historical_17616_reinspection": relaxed_manifest[
                "historical_17616_reinspection"
            ],
        },
        "records": records,
        "comparison_basis": comparison_basis,
        "contiguous_validation_speed_distribution": {
            speed: comparison_basis["strict_baseline"]["contiguous_validation"][
                "speed_metrics"
            ][speed]["sample_count"]
            for speed in ("slow", "medium", "fast")
        },
        "decision": decision,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(args.output.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(args.output)
    write_report(args.report, payload)
    print(
        f"[VALIDATION] recommended={decision['recommended_experiment']} / "
        f"relaxed_fpr_worse={relaxed_fpr_worse}"
    )
    print("[LOCKED] strict/external Test not used")
    print(f"[RESULT] {args.output}")
    print(f"[REPORT] {args.report}")


if __name__ == "__main__":
    main()
