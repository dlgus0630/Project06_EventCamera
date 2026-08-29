#!/usr/bin/env python3
"""Self-contained synthetic regression for V06 raw/color/offline-builder paths."""

from __future__ import annotations

import tempfile
from pathlib import Path

import cv2
import numpy as np
import torch

from build_v06_dataset import build_session, write_json_atomic
from collect_v06_session import sha256_file, write_png_atomic
from color_presence_gate import ColorGateConfig, config_as_dict, detect_target_presence
from dataset import V06_COLLECTION_VERSION, inspect_dataset_directory, inspect_no_target_directory
from eval_v06_color_gate import evaluate_sessions
from export_b_delivery import (
    LayerQuantization,
    quantize_to_int8,
    round_away_from_zero,
    run_integer_inference,
)
from train import INPUT_NORMALIZATION, TinyCNN


def blue_bgr() -> tuple[int, int, int]:
    hsv = np.uint8([[[105, 255, 255]]])
    return tuple(int(value) for value in cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)[0, 0])


def make_session(root: Path, session_id: str, target_present: int) -> Path:
    session_directory = root / session_id
    frames_directory = session_directory / "frames"
    frames_directory.mkdir(parents=True)
    config = ColorGateConfig(minimum_area=100.0, maximum_area=2_000.0)
    frame_records = []
    for index in range(3):
        frame = np.zeros((96, 128, 3), dtype=np.uint8)
        x0 = 16 + index * 12
        color = blue_bgr() if target_present else (255, 255, 255)
        cv2.rectangle(frame, (x0, 32), (x0 + 24, 56), color, thickness=-1)
        relative = Path("frames") / f"frame_{index:06d}.png"
        path = session_directory / relative
        write_png_atomic(path, frame)
        frame_records.append(
            {
                "capture_session_id": session_id,
                "capture_split": "validation",
                "frame_sequence_index": index,
                "previous_frame_index": index - 1 if index else None,
                "current_frame_index": index,
                "captured_at_utc": f"2026-08-28T00:00:0{index}+00:00",
                "monotonic_ns": (index + 1) * 1_000_000,
                "camera_fps": 30,
                "camera_motion": "fixed",
                "motion_speed_bin": "medium",
                "target_present_ground_truth": target_present,
                "label_source": "TARGET_MARKER" if target_present else "NO_TARGET",
                "frame_relative_path": relative.as_posix(),
                "frame_sha256": sha256_file(path),
                "color_gate_preview_present": bool(target_present),
                "color_gate_preview_area": 576.0 if target_present else 0.0,
            }
        )
    session = {
        "collection_version": V06_COLLECTION_VERSION,
        "session_id": session_id,
        "capture_split": "validation",
        "target_present_ground_truth": target_present,
        "label_source": "TARGET_MARKER" if target_present else "NO_TARGET",
        "camera_motion": "fixed",
        "motion_speed_bin": "medium",
        "environment_note": "synthetic V06 self-test",
        "stored_frame_count": len(frame_records),
        "camera": {"device": 0, "width": 128, "height": 96, "fps": 30},
        "color_gate_candidate": config_as_dict(config),
    }
    write_json_atomic(session_directory / "frames.json", frame_records)
    write_json_atomic(session_directory / "session.json", session)
    return session_directory


def test_fake_quant_bit_exact(root: Path) -> None:
    torch.manual_seed(42)
    model = TinyCNN()
    output_scales = {
        "conv1": 0.03,
        "conv2": 0.08,
        "conv3": 0.20,
        "conv4": 0.80,
    }
    layers = {}
    quantization = {}
    input_scale = 1.0 / INPUT_NORMALIZATION
    for name in ("conv1", "conv2", "conv3", "conv4"):
        layer = getattr(model, name)
        weight = layer.weight.detach().numpy()
        weight_scale = max(float(np.max(np.abs(weight))) / 127.0, 1.0 / (127.0 * 127.0))
        output_scale = output_scales[name]
        multiplier = max(
            1,
            int(round_away_from_zero(input_scale * weight_scale / output_scale * (1 << 24))),
        )
        clamp = [0, 127] if name != "conv4" else [-128, 127]
        layers[name] = {
            "input_scale": input_scale,
            "output_scale": output_scale,
            "shift": 24,
            "clamp": clamp,
        }
        quantization[name] = LayerQuantization(
            weight=quantize_to_int8(weight, weight_scale),
            weight_scale=weight_scale,
            output_scale=output_scale,
            multiplier=multiplier,
            stride=int(layer.stride[0]),
            padding=int(layer.padding[0]),
            relu=name != "conv4",
            clamp_min=clamp[0],
            clamp_max=clamp[1],
        )
        input_scale = output_scale
    scales_path = root / "synthetic_qat_scales.json"
    write_json_atomic(
        scales_path,
        {"rounding": "ties_away_from_zero", "shift": 24, "layers": layers},
    )
    rng = np.random.default_rng(42)
    input_hwc = rng.integers(0, 32, size=(64, 64, 2), dtype=np.int8)
    expected = run_integer_inference(input_hwc, quantization)["conv4"][0]
    model.enable_rtl_fake_quant(scales_path)
    input_chw = np.transpose(input_hwc, (2, 0, 1)).astype(np.float32)
    fake_output = model(torch.from_numpy(input_chw[None] / INPUT_NORMALIZATION))[0, 0]
    actual = round_away_from_zero(
        fake_output.detach().numpy() / output_scales["conv4"]
    ).astype(np.int8)
    assert np.array_equal(actual, expected)
    fake_output.sum().backward()
    assert all(parameter.grad is not None for parameter in model.parameters())


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="v06_pipeline_test_") as temporary_text:
        root = Path(temporary_text)
        test_fake_quant_bit_exact(root)
        raw_root = root / "raw"
        dataset_root = root / "dataset"
        target_session = make_session(raw_root, "v06_test_target", 1)
        no_target_session = make_session(raw_root, "v06_test_no_target", 0)

        probe = np.zeros((96, 128, 3), dtype=np.uint8)
        cv2.rectangle(probe, (20, 30), (44, 54), blue_bgr(), thickness=-1)
        presence = detect_target_presence(
            probe, ColorGateConfig(minimum_area=100.0, maximum_area=2_000.0)
        )
        assert presence["present"] is True
        assert presence["center_x"] is not None and presence["center_y"] is not None

        target_manifest = build_session(target_session, output_root=dataset_root)
        no_target_manifest = build_session(no_target_session, output_root=dataset_root)
        assert target_manifest["saved_sample_count"] == 2
        assert no_target_manifest["saved_sample_count"] == 2
        assert target_manifest["argmax_used_as_storage_gate"] is False

        _, target_samples, target_errors, _ = inspect_dataset_directory(
            dataset_root / "v06_test_target"
        )
        _, no_target_samples, no_target_errors = inspect_no_target_directory(
            dataset_root / "v06_test_no_target"
        )
        assert not target_errors and len(target_samples) == 2
        assert not no_target_errors and len(no_target_samples) == 2

        color_metrics = evaluate_sessions([target_session, no_target_session])
        assert color_metrics["overall"]["tpr_recall"] == 1.0
        assert color_metrics["overall"]["fpr"] == 0.0
        assert color_metrics["external_test_used"] is False
    print("V06 pipeline self-test: PASS")


if __name__ == "__main__":
    main()
