#!/usr/bin/env python3
"""DEMO_BLUE_01 §12: Raw False Frame과 LOCK_CONFIRM_UPDATES=3 Lock 기동을 분리 측정한다.

`eval_v06_combined.py`는 Session 단위 False Activation만 세므로, DEMO 판정에 필요한
두 가지를 따로 계산한다.

1. Raw False Frame: `combined_valid = color_present && (int8_target_score > SCORE_TH)`가
   참인 개별 Frame 수. 한 Frame만 튀어도 센다.
2. Lock 기동: `combined_valid`가 **연속 3 Frame** 이상 이어질 때만 Lock이 걸린다고 보고
   그 구간 수를 센다. C가 쓰는 `LOCK_CONFIRM_UPDATES=3`과 같은 의미다.

무표적 Validation은 평가 **이전에** 고정한 연속 200 Frame Window 3개로 나눠 본다.
Window 경계는 `--window-size`와 Frame 순서만으로 정해지며 측정 결과를 보고 바꾸지 않는다.

외부 Test 540개는 열지 않는다. 표적 좌표를 Servo 출력처럼 쓰지 않는다.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from build_v06_dataset import load_raw_session, safe_frame_path, write_json_atomic
from color_presence_gate import ColorGateConfig, detect_target_presence_detailed
from eval_v06_combined import safe_manifest_paths
from export_b_delivery import build_quantization, build_result_summary, load_model, run_integer_inference
from v04_retrain_contract import ROOT

LOCK_CONFIRM_UPDATES = 3


def lock_activations(flags: list[bool], confirm_updates: int) -> list[dict[str, int]]:
    """연속 `confirm_updates` Frame 이상 유효한 구간을 Lock 기동 1건으로 센다."""
    runs: list[dict[str, int]] = []
    start = None
    for index, flag in enumerate(flags):
        if flag and start is None:
            start = index
        elif not flag and start is not None:
            if index - start >= confirm_updates:
                runs.append({"start_offset": start + 1, "length": index - start})
            start = None
    if start is not None and len(flags) - start >= confirm_updates:
        runs.append({"start_offset": start + 1, "length": len(flags) - start})
    return runs


def first_lock_offset(flags: list[bool], confirm_updates: int) -> int | None:
    """Lock이 처음 확정되는 Frame Offset(1-based)을 돌려준다."""
    streak = 0
    for index, flag in enumerate(flags, start=1):
        streak = streak + 1 if flag else 0
        if streak >= confirm_updates:
            return index
    return None


def session_flags(
    raw_session_directory: Path,
    dataset_root: Path,
    session: dict,
    quantization,
    normal_score_th: int,
) -> tuple[list[bool], list[bool], list[bool]]:
    """Session의 Frame 순서대로 (color_present, npu_valid, combined_valid)를 만든다."""
    session_id = str(session["session_id"])
    quality_path = dataset_root / session_id / "frame_quality.json"
    quality_records = json.loads(quality_path.read_text(encoding="utf-8"))
    _, frames = load_raw_session(raw_session_directory)
    color_config = ColorGateConfig(**session["color_gate_candidate"])

    color_flags: list[bool] = []
    npu_flags: list[bool] = []
    combined_flags: list[bool] = []
    for record in quality_records:
        frame_record = frames[int(record["current_frame_index"])]
        frame_path = safe_frame_path(
            raw_session_directory, str(frame_record["frame_relative_path"])
        )
        frame = cv2.imread(str(frame_path), cv2.IMREAD_COLOR)
        if frame is None:
            raise RuntimeError(f"Color Frame decode 실패: {frame_path}")
        color_detail, _ = detect_target_presence_detailed(frame, color_config)
        npu_valid = False
        if record["eligible"]:
            sample_path = dataset_root / session_id / str(record["dataset_relative_path"])
            with np.load(sample_path, allow_pickle=False) as payload:
                tensor = payload["input_tensor"]
            int8_result = build_result_summary(
                run_integer_inference(tensor, quantization)["conv4"]
            )
            npu_valid = int(int8_result["target_score"]) > normal_score_th
        color_flags.append(bool(color_detail.present))
        npu_flags.append(npu_valid)
        combined_flags.append(bool(color_detail.present) and npu_valid)
    return color_flags, npu_flags, combined_flags


def windows(flags: list[bool], size: int) -> list[dict[str, object]]:
    """평가 전에 고정한 연속 Window로 나눠 Raw False Frame과 Lock 기동을 센다."""
    result = []
    for index, start in enumerate(range(0, len(flags), size), start=1):
        chunk = flags[start : start + size]
        activations = lock_activations(chunk, LOCK_CONFIRM_UPDATES)
        result.append(
            {
                "window_index": index,
                "frame_offset_start": start + 1,
                "frame_offset_end": start + len(chunk),
                "frame_count": len(chunk),
                "raw_false_frame_count": sum(chunk),
                "raw_false_frame_rate": sum(chunk) / len(chunk) if chunk else 0.0,
                "lock_activation_count": len(activations),
                "lock_activations": activations,
                "zero_lock_activation": not activations,
            }
        )
    return result


def evaluate(
    checkpoint: Path,
    split_manifest: Path,
    session_selection: Path,
    raw_session_root: Path,
    dataset_root: Path,
    normal_score_th: int,
    calibration_mode: str,
    window_size: int,
) -> dict[str, object]:
    split = json.loads(split_manifest.read_text(encoding="utf-8"))
    if split.get("test_evaluated") is not False:
        raise RuntimeError("DEMO Split은 Test-blind여야 합니다.")
    calibration = safe_manifest_paths(split["splits"]["train"], "train")
    if calibration_mode == "target_plus_motion_negative":
        calibration.extend(safe_manifest_paths(split["no_target_splits"]["train"], "train"))
    elif calibration_mode != "target_only":
        raise ValueError(f"지원하지 않는 calibration_mode: {calibration_mode}")

    _, model = load_model(checkpoint)
    quantization = build_quantization(model, calibration)

    selection = json.loads(session_selection.read_text(encoding="utf-8"))
    if selection.get("external_test_used") is not False or selection.get("test"):
        raise RuntimeError("Session 선택 목록에 Test가 포함될 수 없습니다.")
    selected = {str(value) for value in selection["validation"]}

    target_sessions: list[dict[str, object]] = []
    no_target_sessions: list[dict[str, object]] = []
    for raw_session_directory in sorted(p for p in raw_session_root.iterdir() if p.is_dir()):
        session, _ = load_raw_session(raw_session_directory)
        session_id = str(session["session_id"])
        if session_id not in selected or session["capture_split"] != "validation":
            continue
        color_flags, npu_flags, combined_flags = session_flags(
            raw_session_directory, dataset_root, session, quantization, normal_score_th
        )
        record = {
            "session_id": session_id,
            "frame_count": len(combined_flags),
            "color_present_frame_count": sum(color_flags),
            "npu_valid_frame_count": sum(npu_flags),
            "combined_valid_frame_count": sum(combined_flags),
        }
        if session["target_present_ground_truth"]:
            record["first_lock_frame_offset"] = first_lock_offset(
                combined_flags, LOCK_CONFIRM_UPDATES
            )
            record["lock_activation_count"] = len(
                lock_activations(combined_flags, LOCK_CONFIRM_UPDATES)
            )
            target_sessions.append(record)
        else:
            record["raw_false_frame_count"] = sum(combined_flags)
            record["lock_activation_count"] = len(
                lock_activations(combined_flags, LOCK_CONFIRM_UPDATES)
            )
            record["prefixed_windows"] = windows(combined_flags, window_size)
            no_target_sessions.append(record)

    missing = sorted(
        selected - {str(r["session_id"]) for r in [*target_sessions, *no_target_sessions]}
    )
    if missing:
        raise RuntimeError(f"선택했지만 평가되지 않은 Validation Session: {missing}")

    raw_false_total = sum(int(r["raw_false_frame_count"]) for r in no_target_sessions)
    lock_total = sum(int(r["lock_activation_count"]) for r in no_target_sessions)
    return {
        "profile_id": "DEMO_BLUE_01",
        "scope": "DEMO_ONLY",
        "document_reference": "B_TO_A_V06_DEMO_BLUE_01 §12",
        "external_test_used": False,
        "checkpoint": str(checkpoint),
        "split_manifest": str(split_manifest),
        "session_selection": str(session_selection),
        "normal_score_th": normal_score_th,
        "calibration_mode": calibration_mode,
        "lock_confirm_updates": LOCK_CONFIRM_UPDATES,
        "window_size": window_size,
        "window_definition_fixed_before_evaluation": True,
        "target_sessions": target_sessions,
        "no_target_sessions": no_target_sessions,
        "no_target_raw_false_frame_total": raw_false_total,
        "no_target_lock_activation_total": lock_total,
        "gates": {
            "no_target_lock_activation_is_zero": lock_total == 0,
            "all_prefixed_windows_zero_lock": all(
                window["zero_lock_activation"]
                for record in no_target_sessions
                for window in record["prefixed_windows"]
            ),
            "target_lock_acquired_all_sessions": all(
                record["first_lock_frame_offset"] is not None for record in target_sessions
            ),
        },
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="DEMO_BLUE_01 Lock 분리 측정")
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--split-manifest", type=Path, required=True)
    parser.add_argument(
        "--session-selection", type=Path, default=Path("ai/demo_blue_01_selected_sessions.json")
    )
    parser.add_argument("--raw-session-root", type=Path, default=Path("ai/v06_raw_private"))
    parser.add_argument("--dataset-root", type=Path, default=Path("ai/v06_dataset_private"))
    parser.add_argument("--normal-score-th", type=int, required=True)
    parser.add_argument(
        "--calibration-mode",
        choices=("target_only", "target_plus_motion_negative"),
        required=True,
    )
    parser.add_argument("--window-size", type=int, default=200)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def main() -> None:
    arguments = parse_args()
    result = evaluate(
        checkpoint=ROOT / arguments.checkpoint,
        split_manifest=ROOT / arguments.split_manifest,
        session_selection=ROOT / arguments.session_selection,
        raw_session_root=ROOT / arguments.raw_session_root,
        dataset_root=ROOT / arguments.dataset_root,
        normal_score_th=arguments.normal_score_th,
        calibration_mode=arguments.calibration_mode,
        window_size=arguments.window_size,
    )
    result["all_gates_pass"] = all(result["gates"].values())
    write_json_atomic(ROOT / arguments.output, result)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
