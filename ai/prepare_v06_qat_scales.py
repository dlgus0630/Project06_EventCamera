#!/usr/bin/env python3
"""Prepare and compare V06 target-only vs target+negative QAT scales."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch

from build_v06_dataset import write_json_atomic
from export_b_delivery import (
    LAYERS,
    build_quantization,
    build_scales_json,
    load_input_tensor,
    load_model,
)
from train import INPUT_NORMALIZATION


DEFAULT_OUTPUT_DIRECTORY = Path("results/v06_candidates")


def training_samples(paths: list[str]) -> list[SimpleNamespace]:
    samples = []
    for text in paths:
        path = Path(text)
        if not path.is_file():
            raise FileNotFoundError(f"Calibration sample 누락: {path}")
        with np.load(path, allow_pickle=False) as payload:
            if str(payload["capture_split"].item()) != "train":
                raise RuntimeError(f"Calibration에는 Train만 허용합니다: {path}")
        samples.append(SimpleNamespace(path=path))
    return samples


def activation_statistics(model, samples, quantization) -> dict[str, object]:
    accumulators = {
        name: {
            "sample_max_abs": [],
            "value_count": 0,
            "preclamp_saturation_count": 0,
            "quantized_zero_count": 0,
        }
        for name in LAYERS
    }
    with torch.no_grad():
        for sample in samples:
            input_hwc = load_input_tensor(sample.path)
            input_chw = np.transpose(input_hwc, (2, 0, 1)).astype(np.float32)
            outputs = model.forward_with_layers(
                torch.from_numpy(input_chw[None] / INPUT_NORMALIZATION)
            )
            for name, output in outputs.items():
                values = output.detach().cpu().numpy().astype(np.float64, copy=False)
                scale = quantization[name].output_scale
                raw_quantized = np.where(
                    values >= 0,
                    np.floor(values / scale + 0.5),
                    np.ceil(values / scale - 0.5),
                )
                clamp_min = quantization[name].clamp_min
                clamp_max = quantization[name].clamp_max
                accumulator = accumulators[name]
                accumulator["sample_max_abs"].append(float(np.max(np.abs(values))))
                accumulator["value_count"] += int(values.size)
                accumulator["preclamp_saturation_count"] += int(
                    np.count_nonzero((raw_quantized < clamp_min) | (raw_quantized > clamp_max))
                )
                accumulator["quantized_zero_count"] += int(np.count_nonzero(raw_quantized == 0))

    result = {}
    for name, accumulator in accumulators.items():
        maxima = np.asarray(accumulator.pop("sample_max_abs"), dtype=np.float64)
        value_count = int(accumulator["value_count"])
        p99 = float(np.percentile(maxima, 99.0)) if maxima.size else 0.0
        maximum = float(maxima.max()) if maxima.size else 0.0
        result[name] = {
            "output_scale_resolution_per_lsb": quantization[name].output_scale,
            "sample_max_abs_p99": p99,
            "sample_max_abs_max": maximum,
            "max_to_p99_outlier_ratio": maximum / p99 if p99 > 0 else float("inf"),
            "preclamp_saturation_count": accumulator["preclamp_saturation_count"],
            "preclamp_saturation_fraction": (
                accumulator["preclamp_saturation_count"] / value_count if value_count else 0.0
            ),
            "quantized_zero_fraction": (
                accumulator["quantized_zero_count"] / value_count if value_count else 0.0
            ),
            "value_count": value_count,
        }
    return result


def prepare(
    checkpoint_path: Path,
    split_manifest_path: Path,
    output_directory: Path,
) -> dict[str, object]:
    split = json.loads(split_manifest_path.read_text(encoding="utf-8"))
    if split.get("test_evaluated") is not False:
        raise RuntimeError("QAT scale 준비는 Test-blind Split에서만 허용합니다.")
    target_samples = training_samples(split["splits"]["train"])
    no_target_samples = training_samples(split["no_target_splits"]["train"])
    _, model = load_model(checkpoint_path)
    output_directory.mkdir(parents=True, exist_ok=True)

    modes = {
        "target_only": target_samples,
        "target_plus_motion_negative": [*target_samples, *no_target_samples],
    }
    mode_results = {}
    for mode, samples in modes.items():
        quantization = build_quantization(model, samples)
        scales = build_scales_json(quantization)
        scales.update(
            {
                "v06_calibration_mode": mode,
                "calibration_sample_count": len(samples),
                "external_test_used": False,
            }
        )
        scales_path = output_directory / f"qat_scales_{mode}.json"
        write_json_atomic(scales_path, scales)
        mode_results[mode] = {
            "scales_path": str(scales_path),
            "sample_count": len(samples),
            "activation_statistics": activation_statistics(model, samples, quantization),
        }

    comparison = {
        name: {
            "target_only_output_scale": mode_results["target_only"]["activation_statistics"][name]["output_scale_resolution_per_lsb"],
            "target_plus_motion_negative_output_scale": mode_results["target_plus_motion_negative"]["activation_statistics"][name]["output_scale_resolution_per_lsb"],
            "scale_ratio_plus_negative_over_target_only": (
                mode_results["target_plus_motion_negative"]["activation_statistics"][name]["output_scale_resolution_per_lsb"]
                / mode_results["target_only"]["activation_statistics"][name]["output_scale_resolution_per_lsb"]
            ),
        }
        for name in LAYERS
    }
    result = {
        "scope": "v06_train_calibration_only",
        "checkpoint": str(checkpoint_path),
        "split_manifest": str(split_manifest_path),
        "external_test_used": False,
        "modes": mode_results,
        "comparison": comparison,
    }
    write_json_atomic(output_directory / "qat_scale_comparison.json", result)
    return result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="V06 QAT scale calibration 비교")
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--split-manifest", type=Path, required=True)
    parser.add_argument("--output-directory", type=Path, default=DEFAULT_OUTPUT_DIRECTORY)
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    result = prepare(arguments.checkpoint, arguments.split_manifest, arguments.output_directory)
    print(json.dumps(result, ensure_ascii=False, indent=2))
