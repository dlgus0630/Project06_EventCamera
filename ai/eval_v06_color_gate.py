#!/usr/bin/env python3
"""Evaluate the shared V06 color gate on raw Validation frames only."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import cv2

from build_v06_dataset import load_raw_session, safe_frame_path, write_json_atomic
from color_presence_gate import ColorGateConfig, config_as_dict, detect_target_presence_detailed


DEFAULT_OUTPUT = Path("results/v06_color_gate_validation.json")


def metrics_from_counts(tp: int, fn: int, fp: int, tn: int) -> dict[str, float | int]:
    return {
        "tp": tp,
        "fn": fn,
        "fp": fp,
        "tn": tn,
        "tpr_recall": tp / (tp + fn) if tp + fn else 0.0,
        "fpr": fp / (fp + tn) if fp + tn else 0.0,
        "precision": tp / (tp + fp) if tp + fp else 0.0,
    }


def evaluate_sessions(session_directories: list[Path]) -> dict[str, object]:
    if not session_directories:
        raise ValueError("Color Gate Validation Session이 없습니다.")
    counts = defaultdict(int)
    condition_counts: dict[str, dict[str, int]] = {
        "fixed": defaultdict(int),
        "moving": defaultdict(int),
    }
    false_negative_frames: list[str] = []
    false_positive_frames: list[str] = []
    reference_config = None
    frame_count = 0
    for session_directory in session_directories:
        session_directory = session_directory.resolve()
        session, frames = load_raw_session(session_directory)
        if session["capture_split"] != "validation":
            raise RuntimeError(
                f"Color threshold 평가에는 validation만 허용합니다: {session_directory}"
            )
        if session["capture_split"] == "test":
            raise RuntimeError("Color Gate Test를 보고 threshold를 조정할 수 없습니다.")
        config = ColorGateConfig(**session["color_gate_candidate"])
        config_dict = config_as_dict(config)
        if reference_config is None:
            reference_config = config_dict
        elif reference_config != config_dict:
            raise RuntimeError("Validation Session 사이 Color Gate 설정이 다릅니다.")
        ground_truth = int(session["target_present_ground_truth"])
        condition = "fixed" if session["camera_motion"] == "fixed" else "moving"
        for record in frames:
            frame_path = safe_frame_path(
                session_directory, str(record["frame_relative_path"])
            )
            frame = cv2.imread(str(frame_path), cv2.IMREAD_COLOR)
            if frame is None:
                raise RuntimeError(f"Color Frame decode 실패: {frame_path}")
            detail, _ = detect_target_presence_detailed(frame, config=config)
            prediction = int(detail.present)
            frame_count += 1
            if ground_truth and prediction:
                outcome = "tp"
            elif ground_truth:
                outcome = "fn"
                false_negative_frames.append(str(frame_path))
            elif prediction:
                outcome = "fp"
                false_positive_frames.append(str(frame_path))
            else:
                outcome = "tn"
            counts[outcome] += 1
            condition_counts[condition][outcome] += 1

    overall = metrics_from_counts(
        counts["tp"], counts["fn"], counts["fp"], counts["tn"]
    )
    by_camera = {
        condition: metrics_from_counts(
            bucket["tp"], bucket["fn"], bucket["fp"], bucket["tn"]
        )
        for condition, bucket in condition_counts.items()
    }
    return {
        "scope": "v06_raw_color_validation_only",
        "frame_count": frame_count,
        "external_test_used": False,
        "threshold_tuned_on_test": False,
        "fixed_color_gate_candidate": reference_config,
        "confusion_matrix": {
            "target_present": {"present": counts["tp"], "absent": counts["fn"]},
            "target_absent": {"present": counts["fp"], "absent": counts["tn"]},
        },
        "overall": overall,
        "by_camera_motion": by_camera,
        "false_negative_frames": false_negative_frames,
        "false_positive_frames": false_positive_frames,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="V06 Color Presence Validation")
    parser.add_argument("session_directories", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    result = evaluate_sessions(arguments.session_directories)
    write_json_atomic(arguments.output, result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
