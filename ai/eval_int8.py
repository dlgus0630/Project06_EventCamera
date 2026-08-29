"""FP32 대비 INT8 Integer Golden Model의 정확도를 같은 Split에서 실측한다.

공통 규격 §35가 Handoff에 요구하는
"FP32 Accuracy/MAE와 INT8 변환 후 Accuracy/MAE"를 채우기 위한 모듈이다.

INT8 경로는 전달물 Golden과 동일한 `run_integer_inference`를 그대로 쓴다.
따라서 여기서 나온 수치는 A의 RTL이 재현할 값과 같은 경로에서 나온 것이다.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import torch

from dataset import (
    HEATMAP_CELL_SIZE,
    HEATMAP_WIDTH,
    inspect_dataset_directory,
    inspect_no_target_directory,
)
from export_b_delivery import (
    build_quantization,
    build_result_summary,
    load_model,
    run_integer_inference,
)
from train import INPUT_NORMALIZATION
from v04_retrain_contract import (
    MODEL_VERSION,
    assert_external_sessions_absent,
    manifest_samples,
    project_path_key,
    sample_path_index,
)


def _target_from_cell(heatmap_x: int, heatmap_y: int) -> tuple[int, int]:
    """동결된 Mapping: target = cell*8 + 4."""
    half = HEATMAP_CELL_SIZE // 2
    return heatmap_x * HEATMAP_CELL_SIZE + half, heatmap_y * HEATMAP_CELL_SIZE + half


def evaluate(split_paths: list[Path], model, quantization) -> dict[str, float]:
    fp32_hit = int8_hit = 0
    fp32_dx: list[float] = []
    fp32_dy: list[float] = []
    int8_dx: list[float] = []
    int8_dy: list[float] = []
    agree = 0

    model.eval()
    for path in split_paths:
        with np.load(path, allow_pickle=False) as payload:
            tensor_hwc = payload["input_tensor"]
            label_x, label_y = (int(v) for v in payload["heatmap_xy"])
        true_tx, true_ty = _target_from_cell(label_x, label_y)

        # --- FP32 경로 (train.py와 동일한 정규화/축 순서) ---
        chw = np.transpose(tensor_hwc, (2, 0, 1)).astype(np.float32)
        chw /= INPUT_NORMALIZATION
        with torch.no_grad():
            logits = model(torch.from_numpy(chw).unsqueeze(0))
        flat = int(torch.argmax(logits.reshape(-1)).item())
        fy, fx = divmod(flat, HEATMAP_WIDTH)
        if (fx, fy) == (label_x, label_y):
            fp32_hit += 1
        ftx, fty = _target_from_cell(fx, fy)
        fp32_dx.append(abs(ftx - true_tx))
        fp32_dy.append(abs(fty - true_ty))

        # --- INT8 경로 (전달물 Golden과 동일 코드) ---
        outputs = run_integer_inference(tensor_hwc, quantization)
        summary = build_result_summary(outputs["conv4"])
        qx, qy = summary["heatmap_x"], summary["heatmap_y"]
        if (qx, qy) == (label_x, label_y):
            int8_hit += 1
        int8_dx.append(abs(summary["target_x"] - true_tx))
        int8_dy.append(abs(summary["target_y"] - true_ty))

        if (qx, qy) == (fx, fy):
            agree += 1

    n = len(split_paths)
    return {
        "samples": n,
        "fp32_cell_accuracy": fp32_hit / n,
        "fp32_target_x_mae_px": float(np.mean(fp32_dx)),
        "fp32_target_y_mae_px": float(np.mean(fp32_dy)),
        "fp32_target_mean_mae_px": float(np.mean(fp32_dx + fp32_dy)),
        "int8_cell_accuracy": int8_hit / n,
        "int8_target_x_mae_px": float(np.mean(int8_dx)),
        "int8_target_y_mae_px": float(np.mean(int8_dy)),
        "int8_target_mean_mae_px": float(np.mean(int8_dx + int8_dy)),
        "fp32_int8_cell_agreement": agree / n,
        "fp32_to_int8_accuracy_drop": (fp32_hit - int8_hit) / n,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="FP32 vs INT8 정확도 실측")
    parser.add_argument("--checkpoint", type=Path,
                        default=Path("weights/tiny_cnn_fp32_model_v04.pt"))
    parser.add_argument("--dataset-dir", type=Path,
                        default=Path("ai/dataset_samples_target_v03_strict"))
    parser.add_argument(
        "--additional-dataset-dir",
        type=Path,
        action="append",
        default=[Path("ai/dataset_samples_target_v04_private")],
    )
    parser.add_argument(
        "--no-target-dir",
        type=Path,
        default=Path("ai/no_target_samples_v03"),
    )
    parser.add_argument(
        "--additional-no-target-dir",
        type=Path,
        action="append",
        default=[Path("ai/no_target_samples_v04_private")],
    )
    parser.add_argument("--split-manifest", type=Path,
                        default=Path("results/model_v04_split.json"))
    parser.add_argument(
        "--calibration-split-manifest",
        type=Path,
        default=None,
        help="생략하면 --split-manifest의 train target을 Quantization Calibration에 사용",
    )
    parser.add_argument("--split", default="test",
                        choices=("train", "validation", "test"))
    parser.add_argument(
        "--calibration-mode",
        choices=("target_only", "target_plus_motion_negative"),
        default=None,
    )
    parser.add_argument(
        "--allow-empty-event-tensor",
        action="store_true",
        help=(
            "Event가 0인 Target Sample을 오류로 보지 않는다. Color Mask 반경을 줄이면 "
            "Event가 사라지는 Sample이 생기는데, 이를 버리면 동결 Split이 바뀌므로 "
            "분모에 그대로 남기기 위한 명시적 허용이다."
        ),
    )
    parser.add_argument("--output", type=Path,
                        default=Path("results/model_v04_int8_accuracy.json"))
    args = parser.parse_args()
    if args.split == "test" and args.output.exists():
        raise FileExistsError(
            "INT8 strict Test 재실행을 막기 위해 기존 결과를 덮어쓰지 않습니다: "
            f"{args.output}"
        )

    checkpoint, model = load_model(args.checkpoint)
    if checkpoint.get("model_version") != MODEL_VERSION:
        raise RuntimeError("INT8 평가는 model_v04 checkpoint만 허용합니다.")
    valid_samples = []
    errors = []
    for directory in dict.fromkeys(
        [args.dataset_dir, *args.additional_dataset_dir]
    ):
        _, samples, directory_errors, _ = inspect_dataset_directory(
            directory,
            allow_empty_event_tensor=args.allow_empty_event_tensor,
        )
        valid_samples.extend(samples)
        errors.extend(directory_errors)
    if errors:
        raise RuntimeError(f"Dataset 검증 오류: {errors[0]}")
    no_target_samples = []
    no_target_errors = []
    for directory in dict.fromkeys(
        [args.no_target_dir, *args.additional_no_target_dir]
    ):
        _, samples, directory_errors = inspect_no_target_directory(directory)
        no_target_samples.extend(samples)
        no_target_errors.extend(directory_errors)
    if no_target_errors:
        raise RuntimeError(f"No-target Dataset 검증 오류: {no_target_errors[0]}")
    assert_external_sessions_absent([*valid_samples, *no_target_samples])
    manifest = json.loads(args.split_manifest.read_text(encoding="utf-8"))
    if manifest.get("model_version") != MODEL_VERSION:
        raise RuntimeError("Split Manifest가 model_v04가 아닙니다.")
    calibration_mode = args.calibration_mode or manifest.get("calibration_mode")
    if calibration_mode not in {"target_only", "target_plus_motion_negative"}:
        raise RuntimeError("Split Manifest에 선택된 Calibration mode가 없습니다.")
    if args.split == "test":
        if manifest.get("test_status") != "EVALUATED_ONCE_FINAL":
            raise RuntimeError("FP32 최종 Test 승격 전에는 INT8 Test를 실행할 수 없습니다.")
        if manifest.get("calibration_mode") != calibration_mode:
            raise RuntimeError(
                "Validation에서 선택한 Calibration mode와 다릅니다: "
                f"선택={manifest.get('calibration_mode')}, 요청={calibration_mode}"
            )
    calibration_manifest_path = (
        args.calibration_split_manifest or args.split_manifest
    )
    calibration_manifest = json.loads(
        calibration_manifest_path.read_text(encoding="utf-8")
    )
    if calibration_manifest.get("model_version") != MODEL_VERSION:
        raise RuntimeError("Calibration Split Manifest가 model_v04가 아닙니다.")
    samples_by_path = sample_path_index(valid_samples)
    calibration_samples = manifest_samples(
        samples_by_path,
        calibration_manifest["splits"]["train"],
        "Quantization Calibration target",
    )
    if calibration_mode == "target_plus_motion_negative":
        no_target_by_path = sample_path_index(no_target_samples)
        calibration_samples.extend(
            manifest_samples(
                no_target_by_path,
                calibration_manifest["no_target_splits"]["train"],
                "Quantization Calibration no-target",
            )
        )
    quantization = build_quantization(model, calibration_samples)

    paths = [project_path_key(p) for p in manifest["splits"][args.split]]
    metrics = evaluate(paths, model, quantization)

    print(f"Split={args.split}  Sample={metrics['samples']}")
    print(f"  FP32  Cell Accuracy {metrics['fp32_cell_accuracy']:.4f}"
          f"  Target MAE {metrics['fp32_target_mean_mae_px']:.3f} px")
    print(f"  INT8  Cell Accuracy {metrics['int8_cell_accuracy']:.4f}"
          f"  Target MAE {metrics['int8_target_mean_mae_px']:.3f} px")
    print(f"  양자화 손실  Accuracy {metrics['fp32_cell_accuracy'] - metrics['int8_cell_accuracy']:+.4f}"
          f"  MAE {metrics['int8_target_mean_mae_px'] - metrics['fp32_target_mean_mae_px']:+.3f} px")
    print(f"  FP32/INT8 예측 Cell 일치율 {metrics['fp32_int8_cell_agreement']:.4f}")

    payload = {
        "model_version": checkpoint.get("model_version"),
        "base_spec_version": checkpoint.get("base_spec_version"),
        "checkpoint": str(args.checkpoint),
        "split_manifest": str(args.split_manifest),
        "split": args.split,
        "quantization_calibration_split": calibration_mode,
        "quantization_calibration_manifest": str(calibration_manifest_path),
        "quantization_calibration_sample_count": len(calibration_samples),
        **metrics,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
    print(f"기록: {args.output}")


if __name__ == "__main__":
    main()
