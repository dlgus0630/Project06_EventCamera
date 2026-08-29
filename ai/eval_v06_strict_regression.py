#!/usr/bin/env python3
"""A_TO_B_V06 §10.2 통과 기준을 기존 strict 회귀 Dataset에서 측정한다.

§10.2의 네 기준(INT8 Cell Accuracy >=95%, INT8 Target Mean MAE <=1.0px,
FP32/INT8 Cell Agreement >=97%, FP32->INT8 하락 <=2pp)의 대상은 V06 연속
Validation이 아니라 **기존 strict 회귀 Dataset**이다. 연속 Validation 기준은
§11.2 Combined 쪽이며 서로 다른 대상이므로 분리해 측정한다.

Quantization Scale은 §10.1에 따라 V06 Train split에서만 만든다. 회귀 Dataset은
평가에만 쓰고 Calibration에 넣지 않는다. 외부 Test 540개는 열지 않는다.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch

from eval_v06_combined import safe_manifest_paths
from export_b_delivery import (
    build_quantization,
    build_result_summary,
    load_model,
    run_integer_inference,
)
from train import INPUT_NORMALIZATION
from v04_retrain_contract import EXTERNAL_SEQUENCE_DIRECTORY, ROOT

HEATMAP_WIDTH = 8


def load_strict_samples(directory: Path) -> list[SimpleNamespace]:
    """기존 strict Dataset NPZ를 읽어 Label Cell과 좌표를 뽑는다."""
    external_root = EXTERNAL_SEQUENCE_DIRECTORY.resolve()
    samples: list[SimpleNamespace] = []
    for path in sorted(directory.glob("*.npz")):
        if external_root in path.resolve().parents:
            raise RuntimeError(f"외부 Test 경로가 회귀 대상에 포함됐습니다: {path}")
        with np.load(path, allow_pickle=True) as payload:
            if "heatmap_xy" not in payload.files:
                continue
            heatmap = payload["heatmap_xy"]
            if heatmap is None or np.size(heatmap) == 0:
                continue
            samples.append(
                SimpleNamespace(
                    path=path,
                    tensor=payload["input_tensor"].copy(),
                    heatmap_x=int(heatmap[0]),
                    heatmap_y=int(heatmap[1]),
                    target_x=int(payload["target_xy"][0]),
                    target_y=int(payload["target_xy"][1]),
                )
            )
    if not samples:
        raise RuntimeError(f"strict 회귀 Sample이 없습니다: {directory}")
    return samples


def evaluate(checkpoint: Path, split_manifest: Path, directory: Path,
             calibration_mode: str) -> dict[str, object]:
    _, model = load_model(checkpoint)
    model.eval()

    split = json.loads(split_manifest.read_text(encoding="utf-8"))
    calibration = safe_manifest_paths(split["splits"]["train"], "train")
    if calibration_mode == "target_plus_motion_negative":
        calibration = calibration + safe_manifest_paths(
            split["no_target_splits"]["train"], "train"
        )
    quantization = build_quantization(model, calibration)

    samples = load_strict_samples(directory)
    int8_hits = fp32_hits = agreements = 0
    int8_errors: list[float] = []

    for sample in samples:
        int8 = build_result_summary(
            run_integer_inference(sample.tensor, quantization)["conv4"]
        )
        chw = np.transpose(sample.tensor, (2, 0, 1)).astype(np.float32)
        chw /= INPUT_NORMALIZATION
        with torch.no_grad():
            logits = model(torch.from_numpy(chw).unsqueeze(0))
        flat = int(torch.argmax(logits.reshape(-1)).item())
        fp32_y, fp32_x = divmod(flat, HEATMAP_WIDTH)

        label = (sample.heatmap_x, sample.heatmap_y)
        if (int8["heatmap_x"], int8["heatmap_y"]) == label:
            int8_hits += 1
        if (fp32_x, fp32_y) == label:
            fp32_hits += 1
        if (fp32_x, fp32_y) == (int8["heatmap_x"], int8["heatmap_y"]):
            agreements += 1
        int8_errors.append(
            float(
                max(
                    abs(int8["target_x"] - sample.target_x),
                    abs(int8["target_y"] - sample.target_y),
                )
            )
        )

    count = len(samples)
    int8_accuracy = int8_hits / count
    fp32_accuracy = fp32_hits / count
    agreement = agreements / count
    mean_mae = float(np.mean(int8_errors))
    drop_pp = (fp32_hits - int8_hits) / count * 100.0

    return {
        "document_reference": "A_TO_B_V06_AC_PRESERVING_MODEL_REDESIGN_001 §10.2",
        "scope": "existing_strict_regression_dataset_only",
        "external_test_used": False,
        "checkpoint": str(checkpoint.relative_to(ROOT)),
        "calibration_split_manifest": str(split_manifest.relative_to(ROOT)),
        "calibration_mode": calibration_mode,
        "calibration_sample_count": len(calibration),
        "regression_directory": str(directory.relative_to(ROOT)),
        "regression_sample_count": count,
        "fp32_cell_accuracy": fp32_accuracy,
        "int8_cell_accuracy": int8_accuracy,
        "int8_target_mean_mae_px": mean_mae,
        "fp32_int8_cell_agreement": agreement,
        "fp32_to_int8_accuracy_drop_pp": drop_pp,
        "gates": {
            "int8_cell_accuracy_ge_0_95": int8_accuracy >= 0.95,
            "int8_target_mean_mae_le_1_0_px": mean_mae <= 1.0,
            "fp32_int8_cell_agreement_ge_0_97": agreement >= 0.97,
            "fp32_to_int8_drop_le_2_pp": drop_pp <= 2.0,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="V06 §10.2 strict 회귀 평가")
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--split-manifest", type=Path, required=True)
    parser.add_argument(
        "--regression-dir",
        type=Path,
        default=Path("ai/dataset_samples_target_v03_strict"),
    )
    parser.add_argument(
        "--calibration-mode",
        choices=("target_only", "target_plus_motion_negative"),
        default="target_plus_motion_negative",
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    result = evaluate(
        ROOT / args.checkpoint,
        ROOT / args.split_manifest,
        ROOT / args.regression_dir,
        args.calibration_mode,
    )
    result["all_gates_pass"] = all(result["gates"].values())
    if args.output:
        path = ROOT / args.output
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"기록: {path}")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
