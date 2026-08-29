#!/usr/bin/env python3
"""Validation-only V06 Color Gate + FP32/RTL-INT8 combined reference."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import torch

from build_v06_dataset import load_raw_session, safe_frame_path, write_json_atomic
from color_presence_gate import ColorGateConfig, detect_target_presence_detailed
from export_b_delivery import build_quantization, build_result_summary, load_model, run_integer_inference
from train import INPUT_NORMALIZATION


DEFAULT_SESSION_SELECTION = Path("ai/v06_selected_sessions.json")


def safe_manifest_paths(paths: list[str], expected_split: str) -> list[SimpleNamespace]:
    samples = []
    for text in paths:
        path = Path(text)
        if not path.is_file():
            raise FileNotFoundError(f"Split sample 누락: {path}")
        with np.load(path, allow_pickle=False) as payload:
            stored_split = None
            if "capture_split" in payload.files:
                stored_split = str(payload["capture_split"].item())
                if stored_split != expected_split:
                    raise RuntimeError(f"Split metadata 불일치: {path}={stored_split}")
            if expected_split == "train" and stored_split == "test":
                raise RuntimeError(f"Calibration에 Test가 포함됐습니다: {path}")
        samples.append(SimpleNamespace(path=path))
    return samples


def percentile(values: list[float], quantile: float) -> float:
    return float(np.percentile(np.asarray(values, dtype=np.float64), quantile)) if values else float("inf")


def evaluate_combined(
    *,
    checkpoint_path: Path,
    split_manifest_path: Path,
    raw_session_root: Path,
    dataset_root: Path,
    normal_score_th: int,
    calibration_mode: str,
    session_selection_path: Path,
) -> dict[str, object]:
    if not -128 <= normal_score_th <= 127:
        raise ValueError("normal_score_th는 signed INT8 범위여야 합니다.")
    split = json.loads(split_manifest_path.read_text(encoding="utf-8"))
    if split.get("test_evaluated") is not False:
        raise RuntimeError("V06 후보 Split은 Test-blind여야 합니다.")
    target_calibration = safe_manifest_paths(split["splits"]["train"], "train")
    calibration = list(target_calibration)
    if calibration_mode == "target_plus_motion_negative":
        calibration.extend(
            safe_manifest_paths(split["no_target_splits"]["train"], "train")
        )
    elif calibration_mode != "target_only":
        raise ValueError(f"지원하지 않는 calibration_mode: {calibration_mode}")
    _, model = load_model(checkpoint_path)
    quantization = build_quantization(model, calibration)
    selection = json.loads(session_selection_path.read_text(encoding="utf-8"))
    if selection.get("external_test_used") is not False or selection.get("test"):
        raise RuntimeError("Combined Validation Session 선택 목록에 Test가 포함될 수 없습니다.")
    selected_validation_sessions = {str(value) for value in selection["validation"]}
    if not selected_validation_sessions:
        raise RuntimeError("Combined Validation Session 선택 목록이 비어 있습니다.")

    target_total = 0
    target_combined_valid = 0
    no_target_total = 0
    no_target_combined_valid = 0
    int8_target_hits = 0
    fp32_target_hits = 0
    agreement_hits = 0
    eligible_target_count = 0
    valid_target_hits = 0
    valid_target_count = 0
    position_errors: list[float] = []
    target_sequence_results = []
    no_target_sequence_results = []
    condition = {
        "fixed": defaultdict(int),
        "moving": defaultdict(int),
    }

    session_directories = sorted(path for path in raw_session_root.iterdir() if path.is_dir())
    if not session_directories:
        raise RuntimeError("V06 raw Validation Session이 없습니다.")
    for raw_session_directory in session_directories:
        session, frames = load_raw_session(raw_session_directory)
        if session["capture_split"] != "validation":
            continue
        if session["capture_split"] == "test":
            raise RuntimeError("Combined Validation에 Test Session을 사용할 수 없습니다.")
        session_id = str(session["session_id"])
        if session_id not in selected_validation_sessions:
            continue
        quality_path = dataset_root / session_id / "frame_quality.json"
        if not quality_path.is_file():
            raise FileNotFoundError(f"Offline Builder quality manifest 누락: {quality_path}")
        quality_records = json.loads(quality_path.read_text(encoding="utf-8"))
        color_config = ColorGateConfig(**session["color_gate_candidate"])
        is_target = bool(session["target_present_ground_truth"])
        camera_condition = "fixed" if session["camera_motion"] == "fixed" else "moving"
        first_valid_offset = None
        sequence_false_activations = 0
        for offset, record in enumerate(quality_records, start=1):
            current_index = int(record["current_frame_index"])
            frame_record = frames[current_index]
            frame_path = safe_frame_path(
                raw_session_directory, str(frame_record["frame_relative_path"])
            )
            frame = cv2.imread(str(frame_path), cv2.IMREAD_COLOR)
            if frame is None:
                raise RuntimeError(f"Color Frame decode 실패: {frame_path}")
            color_detail, _ = detect_target_presence_detailed(frame, color_config)
            combined_valid = False
            int8_hit = False
            fp32_hit = False
            agreement = False
            int8_result = None
            expected_cell = None
            if record["eligible"]:
                sample_path = dataset_root / session_id / str(record["dataset_relative_path"])
                with np.load(sample_path, allow_pickle=False) as payload:
                    tensor = payload["input_tensor"]
                    if is_target:
                        expected_cell = tuple(int(value) for value in payload["heatmap_xy"])
                        target_xy = tuple(int(value) for value in payload["target_xy"])
                int8_result = build_result_summary(
                    run_integer_inference(tensor, quantization)["conv4"]
                )
                chw = np.transpose(tensor, (2, 0, 1)).astype(np.float32) / INPUT_NORMALIZATION
                with torch.no_grad():
                    fp32_output = model(torch.from_numpy(chw).unsqueeze(0))
                fp32_flat = int(torch.argmax(fp32_output.reshape(-1)).item())
                fp32_y, fp32_x = divmod(fp32_flat, 8)
                combined_valid = bool(
                    color_detail.present and int(int8_result["target_score"]) > normal_score_th
                )
                if is_target and expected_cell is not None:
                    eligible_target_count += 1
                    int8_cell = (int8_result["heatmap_x"], int8_result["heatmap_y"])
                    fp32_cell = (fp32_x, fp32_y)
                    int8_hit = int8_cell == expected_cell
                    fp32_hit = fp32_cell == expected_cell
                    agreement = int8_cell == fp32_cell
                    int8_target_hits += int(int8_hit)
                    fp32_target_hits += int(fp32_hit)
                    agreement_hits += int(agreement)
                    if combined_valid:
                        valid_target_count += 1
                        valid_target_hits += int(int8_hit)
                        error = float(
                            max(
                                abs(int(int8_result["target_x"]) - target_xy[0]),
                                abs(int(int8_result["target_y"]) - target_xy[1]),
                            )
                        )
                        position_errors.append(error)

            if is_target:
                target_total += 1
                target_combined_valid += int(combined_valid)
                condition[camera_condition]["target_total"] += 1
                condition[camera_condition]["target_valid"] += int(combined_valid)
                if combined_valid and first_valid_offset is None:
                    first_valid_offset = offset
            else:
                no_target_total += 1
                no_target_combined_valid += int(combined_valid)
                sequence_false_activations += int(combined_valid)
                condition[camera_condition]["no_target_total"] += 1
                condition[camera_condition]["no_target_valid"] += int(combined_valid)

        if is_target:
            target_sequence_results.append(
                {
                    "session_id": session_id,
                    "acquired": first_valid_offset is not None,
                    "first_valid_frame_offset": first_valid_offset,
                    "within_5_frames": first_valid_offset is not None and first_valid_offset <= 5,
                }
            )
        else:
            no_target_sequence_results.append(
                {
                    "session_id": session_id,
                    "false_activation_count": sequence_false_activations,
                    "zero_false_activation": sequence_false_activations == 0,
                }
            )

    evaluated_sessions = {
        record["session_id"]
        for record in [*target_sequence_results, *no_target_sequence_results]
    }
    missing_sessions = sorted(selected_validation_sessions - evaluated_sessions)
    if missing_sessions:
        raise RuntimeError(f"선택했지만 평가되지 않은 Validation Session: {missing_sessions}")

    target_tpr = target_combined_valid / target_total if target_total else 0.0
    no_target_fpr = no_target_combined_valid / no_target_total if no_target_total else 0.0
    valid_cell_accuracy = valid_target_hits / valid_target_count if valid_target_count else 0.0
    int8_cell_accuracy = int8_target_hits / eligible_target_count if eligible_target_count else 0.0
    fp32_cell_accuracy = fp32_target_hits / eligible_target_count if eligible_target_count else 0.0
    agreement = agreement_hits / eligible_target_count if eligible_target_count else 0.0
    median_error = percentile(position_errors, 50)
    p95_error = percentile(position_errors, 95)
    by_camera = {}
    for name, bucket in condition.items():
        by_camera[name] = {
            "target_tpr": (
                bucket["target_valid"] / bucket["target_total"]
                if bucket["target_total"]
                else 0.0
            ),
            "no_target_fpr": (
                bucket["no_target_valid"] / bucket["no_target_total"]
                if bucket["no_target_total"]
                else 0.0
            ),
            **dict(bucket),
        }
    gates = {
        "target_present_tpr_ge_0_95": target_tpr >= 0.95,
        "no_target_fpr_le_0_01": no_target_fpr <= 0.01,
        "valid_target_cell_accuracy_ge_0_90": valid_cell_accuracy >= 0.90,
        "position_median_le_4_px": median_error <= 4.0,
        "position_p95_le_8_px": p95_error <= 8.0,
        "no_target_zero_false_activation_all_sequences": all(
            record["zero_false_activation"] for record in no_target_sequence_results
        ),
        "target_acquired_all_sequences": all(
            record["acquired"] for record in target_sequence_results
        ),
        "target_first_pass_within_5_all_sequences": all(
            record["within_5_frames"] for record in target_sequence_results
        ),
    }
    return {
        "scope": "v06_combined_validation_only",
        "checkpoint": str(checkpoint_path),
        "split_manifest": str(split_manifest_path),
        "session_selection": str(session_selection_path),
        "evaluated_session_ids": sorted(evaluated_sessions),
        "normal_score_th": normal_score_th,
        "calibration_mode": calibration_mode,
        "external_test_used": False,
        "target_present_tpr": target_tpr,
        "no_target_fpr": no_target_fpr,
        "valid_target_cell_accuracy": valid_cell_accuracy,
        "position_error_definition": "Chebyshev max-axis error in 64x64 tracking pixels",
        "position_median_px": median_error,
        "position_p95_px": p95_error,
        "fp32_target_cell_accuracy": fp32_cell_accuracy,
        "int8_target_cell_accuracy": int8_cell_accuracy,
        "fp32_int8_cell_agreement": agreement,
        "fp32_to_int8_accuracy_drop_pp": (fp32_cell_accuracy - int8_cell_accuracy) * 100.0,
        "target_sequences": target_sequence_results,
        "no_target_sequences": no_target_sequence_results,
        "by_camera_motion": by_camera,
        "gates": gates,
        "combined_gate_pass": all(gates.values()),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="V06 Combined Validation Reference")
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--split-manifest", type=Path, required=True)
    parser.add_argument("--raw-session-root", type=Path, default=Path("ai/v06_raw_private"))
    parser.add_argument("--dataset-root", type=Path, default=Path("ai/v06_dataset_private"))
    parser.add_argument(
        "--session-selection", type=Path, default=DEFAULT_SESSION_SELECTION
    )
    parser.add_argument("--normal-score-th", type=int, required=True)
    parser.add_argument(
        "--calibration-mode",
        choices=("target_only", "target_plus_motion_negative"),
        required=True,
    )
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    result = evaluate_combined(
        checkpoint_path=arguments.checkpoint,
        split_manifest_path=arguments.split_manifest,
        raw_session_root=arguments.raw_session_root,
        dataset_root=arguments.dataset_root,
        normal_score_th=arguments.normal_score_th,
        calibration_mode=arguments.calibration_mode,
        session_selection_path=arguments.session_selection,
    )
    write_json_atomic(arguments.output, result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
