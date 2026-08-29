#!/usr/bin/env python3
"""A_TO_B_V06_LOCALIZATION_DIAGNOSTIC_001의 1회 필수 진단을 생성한다.

이 프로그램은 고정된 V06 selected Train/Validation만 사용한다. 외부 Test 540개는
경로 탐색, Calibration, Threshold 선택, 평가 어느 단계에서도 열지 않는다.
R1 INT8을 위치 진단의 기준으로 삼고 FP32 및 기존 strict 회귀 결과는 분리한다.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import cv2
import numpy as np
import torch

from build_v06_dataset import safe_frame_path
from color_presence_gate import ColorGateConfig, detect_target_presence_detailed
from dataset import map_source_to_label
from eval_v06_combined import safe_manifest_paths
from export_b_delivery import (
    LAYERS,
    build_quantization,
    build_result_summary,
    load_model,
    round_away_from_zero,
    run_integer_inference,
)
from train import (
    INPUT_NORMALIZATION,
    apply_train_augmentation,
    compose_synthetic_target,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SELECTION = ROOT / "ai/v06_selected_sessions.json"
DEFAULT_RAW_ROOT = ROOT / "ai/v06_raw_private"
DEFAULT_DATASET_ROOT = ROOT / "ai/v06_dataset_private"
DEFAULT_CHECKPOINT = ROOT / "weights/v06_candidates/r1_v03_exact.pt"
DEFAULT_SPLIT = ROOT / "results/v06_candidates/r1_v03_exact_split.json"
DEFAULT_OUTPUT = ROOT / "results/v06_localization_diagnostic"
DISTRACTOR_SESSIONS = {"v06_tp_t2_val", "v06_tp_t4_val"}
LOCK_CONFIRM_UPDATES = 3


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_json(value: Any) -> str:
    encoded = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    temporary.replace(path)


def write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    with temporary.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=fields,
            extrasaction="ignore",
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)


def git_text(*args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=ROOT, check=True, text=True, capture_output=True
    )
    return result.stdout.strip()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def condition_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    distances = [int(row["d_cell"]) for row in rows]
    count = len(rows)
    return {
        "frame_count": count,
        "cell_accuracy": (sum(distance == 0 for distance in distances) / count if count else None),
        "median_px": (float(np.percentile(distances, 50)) * 8.0 if count else None),
        "p95_px": (float(np.percentile(distances, 95)) * 8.0 if count else None),
        "within_1_cell_rate": (
            sum(distance <= 1 for distance in distances) / count if count else None
        ),
    }


def cell_energy_argmax(tensor_hwc: np.ndarray, channel: int) -> tuple[int, int]:
    channel_image = tensor_hwc[:, :, channel].astype(np.int32)
    energy = channel_image.reshape(8, 8, 8, 8).sum(axis=(1, 3))
    flat = int(np.argmax(energy.reshape(-1)))
    y, x = divmod(flat, 8)
    return x, y


def top_two(heatmap: np.ndarray) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    flat = heatmap.reshape(-1)
    order = np.argsort(-flat.astype(np.int16), kind="stable")[:2]
    records = []
    for index in order:
        y, x = divmod(int(index), 8)
        records.append((x, y, int(flat[index])))
    return records[0], records[1]


def current_color_label(
    frame: np.ndarray, config: ColorGateConfig
) -> tuple[tuple[int, int] | None, Any]:
    detail, _ = detect_target_presence_detailed(frame, config)
    if not detail.present or detail.center_x is None or detail.center_y is None:
        return None, detail
    height, width = frame.shape[:2]
    mapped = map_source_to_label(detail.center_x, detail.center_y, width, height)
    return (mapped.heatmap_x, mapped.heatmap_y), detail


def load_inventory(
    selection: dict[str, Any], raw_root: Path, dataset_root: Path
) -> tuple[dict[str, Any], str]:
    if selection.get("external_test_used") is not False or selection.get("test"):
        raise RuntimeError("선택 목록은 external_test_used=false, test=[]여야 합니다.")
    session_rows = []
    counts: dict[str, Counter[str]] = {
        "train": Counter(),
        "validation": Counter(),
    }
    dataset_manifest_hashes = []
    for split_name in ("train", "validation"):
        for session_id in selection[split_name]:
            raw_directory = raw_root / session_id
            dataset_directory = dataset_root / session_id
            session_path = raw_directory / "session.json"
            frames_path = raw_directory / "frames.json"
            quality_path = dataset_directory / "frame_quality.json"
            manifest_path = dataset_directory / "dataset_manifest.json"
            for required in (session_path, frames_path, quality_path, manifest_path):
                if not required.is_file():
                    raise FileNotFoundError(required)
            session = read_json(session_path)
            frames = read_json(frames_path)
            quality = read_json(quality_path)
            if session["capture_split"] != split_name:
                raise RuntimeError(f"Session split 불일치: {session_id}")
            if session["capture_split"] == "test":
                raise RuntimeError(f"외부 Test Session 접근 차단: {session_id}")
            target = bool(session["target_present_ground_truth"])
            kind = "target" if target else "no_target"
            eligible = sum(bool(record["eligible"]) for record in quality)
            camera = "fixed" if session["camera_motion"] == "fixed" else "moving"
            counts[split_name][f"{kind}_raw_frames"] += len(frames)
            counts[split_name][f"{kind}_pairs"] += len(quality)
            counts[split_name][f"{kind}_eligible"] += eligible
            counts[split_name][f"{kind}_{camera}_eligible"] += eligible
            if target:
                for record in quality:
                    if record["eligible"]:
                        counts[split_name][
                            f"target_{record['motion_speed_bin']}_eligible"
                        ] += 1
            manifest_sha = sha256_file(manifest_path)
            dataset_manifest_hashes.append(
                {"session_id": session_id, "sha256": manifest_sha}
            )
            session_rows.append(
                {
                    "session_id": session_id,
                    "split": split_name,
                    "kind": kind,
                    "camera_motion": camera,
                    "raw_frame_count": len(frames),
                    "pair_count": len(quality),
                    "eligible_count": eligible,
                    "raw_color_preserved": all(
                        (raw_directory / str(record["frame_relative_path"])).is_file()
                        for record in frames
                    ),
                    "previous_current_index_preserved": all(
                        int(record["previous_frame_index"])
                        == int(record["current_frame_index"]) - 1
                        for record in quality
                    ),
                    "dataset_manifest": str(manifest_path.relative_to(ROOT)),
                    "dataset_manifest_sha256": manifest_sha,
                }
            )
    aggregate = sha256_json(dataset_manifest_hashes)
    return {
        "selection_id": selection["selection_id"],
        "evaluation_dataset": "selected V06 continuous Validation",
        "raw_root": str(raw_root.relative_to(ROOT)),
        "dataset_root": str(dataset_root.relative_to(ROOT)),
        "train_session_count": len(selection["train"]),
        "validation_session_count": len(selection["validation"]),
        "external_test_540_used_count": 0,
        "counts": {name: dict(value) for name, value in counts.items()},
        "raw_color_preserved_all": all(row["raw_color_preserved"] for row in session_rows),
        "previous_current_index_preserved_all": all(
            row["previous_current_index_preserved"] for row in session_rows
        ),
        "sessions": session_rows,
        "dataset_manifest_hashes": dataset_manifest_hashes,
        "dataset_manifest_aggregate_sha256": aggregate,
    }, aggregate


def render_failure(
    output_path: Path,
    row: dict[str, Any],
    previous_frame: np.ndarray,
    current_frame: np.ndarray,
    tensor: np.ndarray,
    heatmap: np.ndarray,
) -> None:
    width, height = 320, 240
    previous = cv2.resize(previous_frame, (width, height))
    current = cv2.resize(current_frame, (width, height))

    def box(image: np.ndarray, cell: tuple[int, int] | None, color: tuple[int, int, int]) -> None:
        if cell is None:
            return
        x, y = cell
        x0, y0 = x * width // 8, y * height // 8
        x1, y1 = (x + 1) * width // 8 - 1, (y + 1) * height // 8 - 1
        cv2.rectangle(image, (x0, y0), (x1, y1), color, 3)

    gt = (int(row["current_gt_x"]), int(row["current_gt_y"]))
    pred = (int(row["int8_pred_x"]), int(row["int8_pred_y"]))
    previous_gt = (
        (int(row["previous_gt_x"]), int(row["previous_gt_y"]))
        if row["previous_gt_x"] != ""
        else None
    )
    box(previous, previous_gt, (255, 255, 0))
    box(current, gt, (0, 255, 0))
    box(current, pred, (0, 0, 255))

    event_panels = []
    for channel in (0, 1):
        event = np.clip(tensor[:, :, channel].astype(np.int16) * 2, 0, 255).astype(np.uint8)
        event = cv2.applyColorMap(event, cv2.COLORMAP_TURBO)
        event_panels.append(cv2.resize(event, (width, height), interpolation=cv2.INTER_NEAREST))

    normalized = heatmap.astype(np.float32)
    normalized -= float(normalized.min())
    if float(normalized.max()) > 0:
        normalized /= float(normalized.max())
    heat = cv2.applyColorMap((normalized * 255).astype(np.uint8), cv2.COLORMAP_TURBO)
    heat = cv2.resize(heat, (width, height), interpolation=cv2.INTER_NEAREST)
    box(heat, gt, (0, 255, 0))
    box(heat, pred, (255, 255, 255))
    box(heat, previous_gt, (255, 255, 0))

    panels = [previous, current, event_panels[0], event_panels[1], heat]
    labels = ["PREVIOUS COLOR", "CURRENT COLOR", "POSITIVE", "NEGATIVE", "INT8 HEATMAP"]
    for panel, label in zip(panels, labels):
        cv2.putText(panel, label, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2)
    canvas = np.concatenate(panels, axis=1)
    header = np.zeros((105, canvas.shape[1], 3), dtype=np.uint8)
    lines = [
        f"session={row['session_id']} frame={row['current_frame_index']} speed={row['speed']} camera={row['camera_motion']}",
        f"GT={gt} PRED={pred} PREV_GT={previous_gt} d_cell={row['d_cell']} pixel={row['pixel_error']}",
        f"top1=({row['top1_x']},{row['top1_y']})/{row['top1_score']} top2=({row['top2_x']},{row['top2_y']})/{row['top2_score']} margin={row['score_margin']}",
        "overlay: current GT=green, prediction=red/white, previous GT=cyan",
    ]
    for index, line in enumerate(lines):
        cv2.putText(
            header, line, (10, 22 + 25 * index), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
            (230, 230, 230), 1, cv2.LINE_AA
        )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(output_path), np.concatenate([header, canvas], axis=0)):
        raise RuntimeError(f"Failure montage 저장 실패: {output_path}")


def implementation_tests(
    output_dir: Path,
    model: torch.nn.Module,
    quantization: dict[str, Any],
    target_records: list[dict[str, Any]],
    index_checks: Counter[str],
) -> dict[str, Any]:
    tests: dict[str, Any] = {}

    probe = np.zeros((64, 64, 2), dtype=np.int8)
    probe[3, 4, 0] = 11
    probe[5, 6, 1] = 23
    chw = np.transpose(probe, (2, 0, 1))
    hwc_chw_ok = (
        chw.shape == (2, 64, 64) and int(chw[0, 3, 4]) == 11 and int(chw[1, 5, 6]) == 23
    )
    tests["hwc_npz_to_chw_int8"] = {"status": "PASS" if hwc_chw_ok else "FAIL"}

    raster_failures = 0
    for y in range(8):
        for x in range(8):
            raster = np.full((8, 8), -128, dtype=np.int8)
            raster[y, x] = 127
            summary = build_result_summary(raster.reshape(1, 8, 8))
            raster_failures += int((summary["heatmap_x"], summary["heatmap_y"]) != (x, y))
    tie = np.zeros((1, 8, 8), dtype=np.int8)
    tie.reshape(-1)[5] = 7
    tie.reshape(-1)[17] = 7
    tie_summary = build_result_summary(tie)
    tests["xy_raster_and_first_max"] = {
        "status": "PASS" if raster_failures == 0 and (tie_summary["heatmap_x"], tie_summary["heatmap_y"]) == (5, 0) else "FAIL",
        "raster_failures": raster_failures,
        "tie_expected_flat_index": 5,
        "tie_actual_xy": [tie_summary["heatmap_x"], tie_summary["heatmap_y"]],
    }

    d4_failures = 0
    for transform in range(8):
        for label_index in range(64):
            source = torch.zeros((2, 64, 64), dtype=torch.float32)
            target = torch.zeros(64, dtype=torch.float32)
            target[label_index] = 1.0
            _, transformed = apply_train_augmentation(source, target, transform, False)
            d4_failures += int(float(transformed.sum()) != 1.0)
    translation_failures = 0
    donor = torch.zeros((2, 64, 64), dtype=torch.float32)
    donor[:, 28:36, 28:36] = 1.0
    background = torch.zeros_like(donor)
    for label_index in range(64):
        _, target = compose_synthetic_target(donor, (32, 32), background, label_index, 16, 1.0)
        translation_failures += int(int(torch.argmax(target).item()) != label_index)
    tests["d4_and_translation_label_transform"] = {
        "status": "PASS" if d4_failures == 0 and translation_failures == 0 else "FAIL",
        "checked_cases": 8 * 64 + 64,
        "d4_mismatches": d4_failures,
        "translation_mismatches": translation_failures,
    }

    index_ok = index_checks["pair_mismatch"] == 0 and index_checks["checked"] > 0
    tests["previous_current_indices"] = {
        "status": "PASS" if index_ok else "FAIL",
        "checked_pairs": index_checks["checked"],
        "mismatches": index_checks["pair_mismatch"],
    }
    label_ok = index_checks["current_label_mismatch"] == 0
    tests["label_is_current_color_center"] = {
        "status": "PASS" if label_ok else "FAIL",
        "checked_eligible_target_frames": index_checks["current_label_checked"],
        "mismatches": index_checks["current_label_mismatch"],
    }

    running_scale = 1.0 / INPUT_NORMALIZATION
    scale_layers = {}
    for name in LAYERS:
        layer = quantization[name]
        scale_layers[name] = {
            "input_scale": running_scale,
            "output_scale": layer.output_scale,
            "shift": 24,
            "clamp": [layer.clamp_min, layer.clamp_max],
        }
        running_scale = layer.output_scale
    scale_path = output_dir / "rtl_fake_quant_scales_diagnostic.json"
    write_json(scale_path, {"rounding": "ties_away_from_zero", "shift": 24, "layers": scale_layers})
    model.enable_rtl_fake_quant(scale_path)
    layer_stats = {
        name: {"checked_tensors": 0, "mismatch_tensors": 0, "first_mismatch": None}
        for name in LAYERS
    }
    for record in target_records[:16]:
        tensor = record["_tensor"]
        integer_layers = run_integer_inference(tensor, quantization)
        input_chw = np.transpose(tensor, (2, 0, 1)).astype(np.float32)
        with torch.no_grad():
            fake_layers = model.forward_with_layers(torch.from_numpy(input_chw[None] / INPUT_NORMALIZATION))
        for name in LAYERS:
            expected = integer_layers[name]
            actual = round_away_from_zero(
                fake_layers[name].detach().numpy()[0] / quantization[name].output_scale
            ).astype(np.int8)
            bucket = layer_stats[name]
            bucket["checked_tensors"] += 1
            mismatch = np.argwhere(actual != expected)
            if mismatch.size:
                bucket["mismatch_tensors"] += 1
                if bucket["first_mismatch"] is None:
                    coord = mismatch[0].tolist()
                    bucket["first_mismatch"] = {
                        "session_id": record["session_id"],
                        "frame_index": record["current_frame_index"],
                        "chw_index": coord,
                        "fake_quant": int(actual[tuple(coord)]),
                        "rtl_integer": int(expected[tuple(coord)]),
                    }
    model._rtl_fake_quant_layers = None
    layer_ok = all(bucket["mismatch_tensors"] == 0 for bucket in layer_stats.values())
    tests["fp32_fake_quant_vs_rtl_int8_layers"] = {
        "status": "PASS" if layer_ok else "FAIL",
        "sample_count": min(16, len(target_records)),
        "layers": layer_stats,
        "first_divergent_layer": next(
            (name for name in LAYERS if layer_stats[name]["mismatch_tensors"]), None
        ),
    }
    tests["all_pass"] = all(
        value.get("status") == "PASS"
        for value in tests.values()
        if isinstance(value, dict) and "status" in value
    )
    return tests


def main() -> None:
    parser = argparse.ArgumentParser(description="V06 localization one-shot diagnostic")
    parser.add_argument("--selection", type=Path, default=DEFAULT_SELECTION)
    parser.add_argument("--raw-root", type=Path, default=DEFAULT_RAW_ROOT)
    parser.add_argument("--dataset-root", type=Path, default=DEFAULT_DATASET_ROOT)
    parser.add_argument("--checkpoint", type=Path, default=DEFAULT_CHECKPOINT)
    parser.add_argument("--split-manifest", type=Path, default=DEFAULT_SPLIT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    selection_path = args.selection.resolve()
    raw_root = args.raw_root.resolve()
    dataset_root = args.dataset_root.resolve()
    checkpoint = args.checkpoint.resolve()
    split_path = args.split_manifest.resolve()
    output_dir = args.output_dir.resolve()
    montage_dir = output_dir / "failure_montage"
    false_dir = output_dir / "color_false_frames"
    montage_dir.mkdir(parents=True, exist_ok=True)
    false_dir.mkdir(parents=True, exist_ok=True)

    selection = read_json(selection_path)
    inventory, dataset_sha = load_inventory(selection, raw_root, dataset_root)
    write_json(output_dir / "dataset_inventory.json", inventory)

    split = read_json(split_path)
    if split.get("test_evaluated") is not False:
        raise RuntimeError("R1 Split은 test_evaluated=false여야 합니다.")
    calibration = safe_manifest_paths(split["splits"]["train"], "train")
    calibration += safe_manifest_paths(split["no_target_splits"]["train"], "train")
    _, model = load_model(checkpoint)
    quantization = build_quantization(model, calibration)

    csv_rows: list[dict[str, Any]] = []
    target_records: list[dict[str, Any]] = []
    false_frames: list[dict[str, Any]] = []
    index_checks: Counter[str] = Counter()
    evaluated_sessions = []

    for session_id in selection["validation"]:
        raw_directory = raw_root / session_id
        dataset_directory = dataset_root / session_id
        session = read_json(raw_directory / "session.json")
        frames = read_json(raw_directory / "frames.json")
        quality = read_json(dataset_directory / "frame_quality.json")
        if session["capture_split"] != "validation" or session["capture_split"] == "test":
            raise RuntimeError(f"Validation 외 Session 평가 차단: {session_id}")
        target_present = bool(session["target_present_ground_truth"])
        camera_motion = "fixed" if session["camera_motion"] == "fixed" else "moving"
        color_config = ColorGateConfig(**session["color_gate_candidate"])
        evaluated_sessions.append(session_id)
        for record in quality:
            previous_index = int(record["previous_frame_index"])
            current_index = int(record["current_frame_index"])
            index_checks["checked"] += 1
            index_checks["pair_mismatch"] += int(previous_index != current_index - 1)
            previous_path = safe_frame_path(
                raw_directory, str(frames[previous_index]["frame_relative_path"])
            )
            current_path = safe_frame_path(
                raw_directory, str(frames[current_index]["frame_relative_path"])
            )
            previous_frame = cv2.imread(str(previous_path), cv2.IMREAD_COLOR)
            current_frame = cv2.imread(str(current_path), cv2.IMREAD_COLOR)
            if previous_frame is None or current_frame is None:
                raise RuntimeError(f"Color Frame decode 실패: {session_id}/{current_index}")
            current_color_cell, current_detail = current_color_label(current_frame, color_config)
            previous_color_cell, _ = current_color_label(previous_frame, color_config)
            row: dict[str, Any] = {
                "session_id": session_id,
                "capture_split": "validation",
                "target_present_ground_truth": int(target_present),
                "eligible": int(bool(record["eligible"])),
                "previous_frame_index": previous_index,
                "current_frame_index": current_index,
                "camera_motion": camera_motion,
                "speed": record["motion_speed_bin"],
                "distractor": (
                    "present" if session_id in DISTRACTOR_SESSIONS else "absent"
                ) if target_present else "no_target",
                "color_present": int(current_detail.present),
                "color_blob_area": float(current_detail.area),
                "dataset_sample": record.get("dataset_relative_path", ""),
                "current_gt_x": "",
                "current_gt_y": "",
                "previous_gt_x": previous_color_cell[0] if previous_color_cell else "",
                "previous_gt_y": previous_color_cell[1] if previous_color_cell else "",
                "fp32_pred_x": "",
                "fp32_pred_y": "",
                "int8_pred_x": "",
                "int8_pred_y": "",
                "top1_x": "",
                "top1_y": "",
                "top1_score": "",
                "top2_x": "",
                "top2_y": "",
                "top2_score": "",
                "score_margin": "",
                "d_cell": "",
                "pixel_error": "",
                "current_match": "",
                "previous_match": "",
                "fp32_current_match": "",
                "fp32_previous_match": "",
                "positive_argmax_x": "",
                "positive_argmax_y": "",
                "negative_argmax_x": "",
                "negative_argmax_y": "",
                "target_event_ratio": record.get("target_event_ratio", ""),
                "edge_or_center": "",
            }
            if record["eligible"]:
                sample_path = dataset_directory / str(record["dataset_relative_path"])
                with np.load(sample_path, allow_pickle=False) as payload:
                    tensor = payload["input_tensor"].copy()
                    if target_present:
                        gt = tuple(int(value) for value in payload["heatmap_xy"])
                    else:
                        gt = None
                integer_layers = run_integer_inference(tensor, quantization)
                heatmap = integer_layers["conv4"].reshape(8, 8)
                summary = build_result_summary(integer_layers["conv4"])
                top1, top2 = top_two(heatmap)
                chw = np.transpose(tensor, (2, 0, 1)).astype(np.float32)
                with torch.no_grad():
                    fp32 = model(torch.from_numpy(chw[None] / INPUT_NORMALIZATION))
                fp32_flat = int(torch.argmax(fp32.reshape(-1)).item())
                fp32_y, fp32_x = divmod(fp32_flat, 8)
                pred = (int(summary["heatmap_x"]), int(summary["heatmap_y"]))
                positive_cell = cell_energy_argmax(tensor, 0)
                negative_cell = cell_energy_argmax(tensor, 1)
                row.update(
                    {
                        "fp32_pred_x": fp32_x,
                        "fp32_pred_y": fp32_y,
                        "int8_pred_x": pred[0],
                        "int8_pred_y": pred[1],
                        "top1_x": top1[0],
                        "top1_y": top1[1],
                        "top1_score": top1[2],
                        "top2_x": top2[0],
                        "top2_y": top2[1],
                        "top2_score": top2[2],
                        "score_margin": top1[2] - top2[2],
                        "positive_argmax_x": positive_cell[0],
                        "positive_argmax_y": positive_cell[1],
                        "negative_argmax_x": negative_cell[0],
                        "negative_argmax_y": negative_cell[1],
                    }
                )
                if target_present:
                    assert gt is not None
                    index_checks["current_label_checked"] += 1
                    index_checks["current_label_mismatch"] += int(current_color_cell != gt)
                    d_cell = max(abs(pred[0] - gt[0]), abs(pred[1] - gt[1]))
                    edge = gt[0] in {0, 7} or gt[1] in {0, 7}
                    row.update(
                        {
                            "current_gt_x": gt[0],
                            "current_gt_y": gt[1],
                            "d_cell": d_cell,
                            "pixel_error": d_cell * 8,
                            "current_match": int(pred == gt),
                            "previous_match": int(pred == previous_color_cell) if previous_color_cell else "",
                            "fp32_current_match": int((fp32_x, fp32_y) == gt),
                            "fp32_previous_match": int((fp32_x, fp32_y) == previous_color_cell) if previous_color_cell else "",
                            "edge_or_center": "edge" if edge else "center",
                            "_tensor": tensor,
                            "_heatmap": heatmap,
                            "_previous_path": str(previous_path),
                            "_current_path": str(current_path),
                        }
                    )
                    target_records.append(row)
                elif current_detail.present:
                    false_record = {
                        "session_id": session_id,
                        "frame_index": current_index,
                        "frame_path": str(current_path.relative_to(ROOT)),
                        "color_blob_area": float(current_detail.area),
                        "int8_pred_cell": [pred[0], pred[1]],
                        "int8_score": int(summary["target_score"]),
                    }
                    false_frames.append(false_record)
                    annotated = current_frame.copy()
                    cv2.putText(
                        annotated,
                        f"RAW COLOR FP {session_id} frame={current_index} area={current_detail.area:.1f}",
                        (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 255), 2,
                    )
                    output_path = false_dir / f"{session_id}_frame_{current_index:06d}.png"
                    if not cv2.imwrite(str(output_path), annotated):
                        raise RuntimeError(f"Color false frame 저장 실패: {output_path}")
                    false_record["diagnostic_image"] = str(output_path.relative_to(ROOT))
            csv_rows.append(row)

    if set(evaluated_sessions) != set(selection["validation"]):
        raise RuntimeError("선택한 Validation Session 일부가 평가되지 않았습니다.")

    public_fields = [
        "session_id", "capture_split", "target_present_ground_truth", "eligible",
        "previous_frame_index", "current_frame_index", "camera_motion", "speed",
        "distractor", "color_present", "color_blob_area", "dataset_sample",
        "current_gt_x", "current_gt_y", "previous_gt_x", "previous_gt_y",
        "fp32_pred_x", "fp32_pred_y", "int8_pred_x", "int8_pred_y",
        "top1_x", "top1_y", "top1_score", "top2_x", "top2_y", "top2_score",
        "score_margin", "d_cell", "pixel_error", "current_match", "previous_match",
        "fp32_current_match", "fp32_previous_match", "positive_argmax_x",
        "positive_argmax_y", "negative_argmax_x", "negative_argmax_y",
        "target_event_ratio", "edge_or_center",
    ]
    write_csv(output_dir / "per_frame_predictions.csv", csv_rows, public_fields)

    histogram = Counter(int(row["d_cell"]) for row in target_records)
    error_histogram = {
        "scope": "R1 RTL-INT8 selected continuous Validation eligible target frames",
        "external_test_used": False,
        "frame_count": len(target_records),
        "d_cell_definition": "max(abs(pred_x-label_x),abs(pred_y-label_y))",
        "d_cell_counts": {str(distance): histogram[distance] for distance in range(8)},
        "pixel_error_definition": "8 * d_cell in 64x64 tracking coordinates",
        "pixel_error_counts": {str(distance * 8): histogram[distance] for distance in range(8)},
        "median_px": float(np.percentile([row["pixel_error"] for row in target_records], 50)),
        "p95_px": float(np.percentile([row["pixel_error"] for row in target_records], 95)),
    }
    write_json(output_dir / "error_histogram.json", error_histogram)

    comparable = [row for row in target_records if row["previous_gt_x"] != ""]
    categories = Counter()
    fp_categories = Counter()
    for row in comparable:
        current, previous = bool(row["current_match"]), bool(row["previous_match"])
        fp_current = bool(row["fp32_current_match"])
        fp_previous = bool(row["fp32_previous_match"])
        categories[
            "both" if current and previous else "current_only" if current else "previous_only" if previous else "neither"
        ] += 1
        fp_categories[
            "both" if fp_current and fp_previous else "current_only" if fp_current else "previous_only" if fp_previous else "neither"
        ] += 1
    previous_result = {
        "scope": "selected continuous Validation target frames with previous Color label",
        "external_test_used": False,
        "comparable_frame_count": len(comparable),
        "int8": {
            "current_accuracy": sum(int(row["current_match"]) for row in comparable) / len(comparable),
            "previous_accuracy": sum(int(row["previous_match"]) for row in comparable) / len(comparable),
            "categories": {name: categories[name] for name in ("current_only", "previous_only", "both", "neither")},
        },
        "fp32": {
            "current_accuracy": sum(int(row["fp32_current_match"]) for row in comparable) / len(comparable),
            "previous_accuracy": sum(int(row["fp32_previous_match"]) for row in comparable) / len(comparable),
            "categories": {name: fp_categories[name] for name in ("current_only", "previous_only", "both", "neither")},
        },
        "channel_argmax": {
            "positive_current_match_rate": sum(
                (row["positive_argmax_x"], row["positive_argmax_y"]) == (row["current_gt_x"], row["current_gt_y"])
                for row in comparable
            ) / len(comparable),
            "positive_previous_match_rate": sum(
                (row["positive_argmax_x"], row["positive_argmax_y"]) == (row["previous_gt_x"], row["previous_gt_y"])
                for row in comparable
            ) / len(comparable),
            "negative_current_match_rate": sum(
                (row["negative_argmax_x"], row["negative_argmax_y"]) == (row["current_gt_x"], row["current_gt_y"])
                for row in comparable
            ) / len(comparable),
            "negative_previous_match_rate": sum(
                (row["negative_argmax_x"], row["negative_argmax_y"]) == (row["previous_gt_x"], row["previous_gt_y"])
                for row in comparable
            ) / len(comparable),
        },
        "time_alignment_root_cause": (
            sum(int(row["previous_match"]) for row in comparable)
            > sum(int(row["current_match"]) for row in comparable)
        ),
    }
    write_json(output_dir / "previous_vs_current_label.json", previous_result)

    condition_sets = {
        "camera_fixed": [row for row in target_records if row["camera_motion"] == "fixed"],
        "camera_moving": [row for row in target_records if row["camera_motion"] == "moving"],
        "speed_slow": [row for row in target_records if row["speed"] == "slow"],
        "speed_medium": [row for row in target_records if row["speed"] == "medium"],
        "speed_fast": [row for row in target_records if row["speed"] == "fast"],
        "distractor_absent": [row for row in target_records if row["distractor"] == "absent"],
        "distractor_present": [row for row in target_records if row["distractor"] == "present"],
        "screen_center": [row for row in target_records if row["edge_or_center"] == "center"],
        "screen_edge": [row for row in target_records if row["edge_or_center"] == "edge"],
        "fixed_slow_medium_simple": [
            row for row in target_records
            if row["camera_motion"] == "fixed"
            and row["speed"] in {"slow", "medium"}
            and row["distractor"] == "absent"
        ],
    }
    per_condition = {
        "scope": "R1 RTL-INT8 selected continuous Validation eligible target frames",
        "external_test_used": False,
        "conditions": {name: condition_metrics(rows) for name, rows in condition_sets.items()},
        "per_cell": {
            f"{x},{y}": condition_metrics([
                row for row in target_records
                if (row["current_gt_x"], row["current_gt_y"]) == (x, y)
            ])
            for y in range(8) for x in range(8)
        },
    }
    write_json(output_dir / "per_condition_metrics.json", per_condition)

    failures = sorted(
        (row for row in target_records if int(row["d_cell"]) > 0),
        key=lambda row: (-int(row["d_cell"]), int(row["score_margin"]), row["session_id"], row["current_frame_index"]),
    )
    montage_index = []
    for index, row in enumerate(failures[:max(64, min(64, len(failures)))], start=1):
        output_path = montage_dir / f"failure_{index:03d}_{row['session_id']}_frame_{row['current_frame_index']:06d}.png"
        previous_frame = cv2.imread(row["_previous_path"], cv2.IMREAD_COLOR)
        current_frame = cv2.imread(row["_current_path"], cv2.IMREAD_COLOR)
        render_failure(output_path, row, previous_frame, current_frame, row["_tensor"], row["_heatmap"])
        montage_index.append(
            {
                "rank": index,
                "image": str(output_path.relative_to(ROOT)),
                "session_id": row["session_id"],
                "frame_index": row["current_frame_index"],
                "d_cell": row["d_cell"],
                "pixel_error": row["pixel_error"],
                "score_margin": row["score_margin"],
            }
        )
    write_json(montage_dir / "index.json", {"failure_count_all": len(failures), "rendered_count": len(montage_index), "all_failures_are_in_per_frame_predictions_csv": True, "items": montage_index})

    by_session_false = defaultdict(list)
    for record in false_frames:
        by_session_false[record["session_id"]].append(record)
    activation_sequences = []
    for session_id, items in by_session_false.items():
        items.sort(key=lambda value: value["frame_index"])
        run: list[dict[str, Any]] = []
        for item in items:
            if run and item["frame_index"] != run[-1]["frame_index"] + 1:
                if len(run) >= LOCK_CONFIRM_UPDATES:
                    activation_sequences.append(run)
                run = []
            run.append(item)
        if len(run) >= LOCK_CONFIRM_UPDATES:
            activation_sequences.append(run)
    false_result = {
        "scope": "selected no-target continuous Validation",
        "external_test_used": False,
        "raw_color_validation_frame_count": inventory["counts"]["validation"]["no_target_raw_frames"],
        "event_pair_validation_count": inventory["counts"]["validation"]["no_target_pairs"],
        "raw_color_false_frame_count": len(false_frames),
        "raw_color_false_frames": false_frames,
        "lock_confirm_updates": LOCK_CONFIRM_UPDATES,
        "sequence_activation_count_after_lock": len(activation_sequences),
        "activation_sequences": [
            [{"session_id": item["session_id"], "frame_index": item["frame_index"]} for item in run]
            for run in activation_sequences
        ],
        "decision": "PASS" if not activation_sequences else "FAIL",
        "note": "연속 Frame 기준으로 3회 확인을 적용했다. 두 raw FP의 공간 연속성 가정 없이도 3연속이 아니면 activation이 되지 않는다.",
    }
    write_json(false_dir / "index.json", false_result)

    score_rows = [row for row in csv_rows if row["eligible"]]
    target_total = sum(
        len(read_json(dataset_root / session_id / "frame_quality.json"))
        for session_id in selection["validation"]
        if read_json(raw_root / session_id / "session.json")["target_present_ground_truth"]
    )
    no_target_total = sum(
        len(read_json(dataset_root / session_id / "frame_quality.json"))
        for session_id in selection["validation"]
        if not read_json(raw_root / session_id / "session.json")["target_present_ground_truth"]
    )
    threshold_sweep = []
    for threshold in range(-128, 128):
        valid_target = [
            row for row in score_rows
            if row["target_present_ground_truth"] and row["color_present"]
            and int(row["top1_score"]) > threshold
        ]
        false_no_target = [
            row for row in score_rows
            if not row["target_present_ground_truth"] and row["color_present"]
            and int(row["top1_score"]) > threshold
        ]
        tpr = len(valid_target) / target_total
        fpr = len(false_no_target) / no_target_total
        threshold_sweep.append(
            {
                "threshold": threshold,
                "target_tpr": tpr,
                "no_target_fpr": fpr,
                "valid_target_count": len(valid_target),
                "valid_target_cell_accuracy": (
                    sum(int(row["current_match"]) for row in valid_target) / len(valid_target)
                    if valid_target else None
                ),
            }
        )
    allowed = [row for row in threshold_sweep if row["target_tpr"] >= 0.95 and row["no_target_fpr"] <= 0.01]
    selected_threshold = max(allowed, key=lambda row: row["threshold"]) if allowed else None
    score_result = {
        "scope": "diagnostic-only threshold selection on selected Validation; not FINAL/Test frozen",
        "selection_rule": "highest signed INT8 threshold retaining TPR>=0.95 and FPR<=0.01",
        "selected": selected_threshold,
        "target_pair_count": target_total,
        "no_target_pair_count": no_target_total,
        "external_test_used": False,
        "sweep": threshold_sweep,
    }
    write_json(output_dir / "score_threshold_diagnostic.json", score_result)

    tests = implementation_tests(output_dir, model, quantization, target_records, index_checks)
    tests["normal_score_threshold"] = score_result
    tests["evidence_files"] = [
        "ai/test_v06_pipeline.py",
        "results/v06_localization_diagnostic/rtl_fake_quant_scales_diagnostic.json",
        "results/v06_localization_diagnostic/per_frame_predictions.csv",
    ]
    write_json(output_dir / "implementation_consistency.json", tests)

    strict_path = ROOT / "results/v06_candidates/r1_v03_exact_strict_regression.json"
    strict_result = read_json(strict_path)
    simple = per_condition["conditions"]["fixed_slow_medium_simple"]
    if previous_result["time_alignment_root_cause"]:
        branch = "ROOT-CAUSE-TIMEALIGN"
        branch_reason = "previous label accuracy exceeds current label accuracy"
    elif simple["cell_accuracy"] is not None and simple["cell_accuracy"] < 0.90 and simple["p95_px"] > 8:
        branch = "NEED-STRUCTURE-CR"
        branch_reason = "fixed/slow-medium/simple subset also has cell accuracy <90% and p95 >8px"
    else:
        branch = "FAIL-LOCALIZE"
        branch_reason = "no allowed single diagnostic branch reaches the localization gates"
    decision = {
        "selected_branch": branch,
        "reason": branch_reason,
        "additional_candidate_count": 0,
        "general_retraining_stopped": branch in {"NEED-STRUCTURE-CR", "FAIL-LOCALIZE"},
        "demo_profile_capture_allowed_as_separate_scope": True,
        "formal_model_v04_final": False,
        "external_test_used": False,
    }
    write_json(output_dir / "decision.json", decision)

    generated_paths = [
        path for path in output_dir.rglob("*")
        if path.is_file() and path.name != "manifest.json"
    ]
    checkpoint_paths = sorted((ROOT / "weights/v06_candidates").glob("*.pt"))
    evaluation_paths = sorted((ROOT / "results/v06_candidates").glob("*_combined_floor.json"))
    evaluation_paths += sorted((ROOT / "results/v06_candidates").glob("*_strict_regression.json"))
    split_paths = sorted((ROOT / "results/v06_candidates").glob("*_split.json"))
    instruction_path = Path("/home/dlgus0630/Downloads/A_TO_B_V06_LOCALIZATION_DIAGNOSTIC_001.md")
    dirty_lines = git_text("status", "--short").splitlines()
    manifest = {
        "document_reference": "A_TO_B_V06_LOCALIZATION_DIAGNOSTIC_001",
        "scope": "one-shot required diagnostic; selected Train/Validation only",
        "created_local_date": "2026-08-29",
        "git_head_before_commit": git_text("rev-parse", "HEAD"),
        "git_dirty_before_commit": bool(dirty_lines),
        "git_dirty_paths_before_commit": dirty_lines,
        "execution_command": "PYTHONPATH=ai ./.venv/bin/python ai/diagnose_v06_localization.py",
        "diagnostic_code": {
            "path": "ai/diagnose_v06_localization.py",
            "sha256": sha256_file(Path(__file__).resolve()),
        },
        "source_instruction": {
            "path": str(instruction_path),
            "sha256": sha256_file(instruction_path),
        },
        "python": sys.version,
        "platform": platform.platform(),
        "packages": {
            "numpy": np.__version__,
            "opencv": cv2.__version__,
            "torch": torch.__version__,
        },
        "external_test_540_used_count": 0,
        "selection": str(selection_path.relative_to(ROOT)),
        "selection_sha256": sha256_file(selection_path),
        "split_manifest": str(split_path.relative_to(ROOT)),
        "split_manifest_sha256": sha256_file(split_path),
        "dataset_manifest_aggregate_sha256": dataset_sha,
        "checkpoint": str(checkpoint.relative_to(ROOT)),
        "checkpoint_sha256": sha256_file(checkpoint),
        "r0_r3_checkpoint_sha256": {
            str(path.relative_to(ROOT)): sha256_file(path) for path in checkpoint_paths
        },
        "r0_r3_split_sha256": {
            str(path.relative_to(ROOT)): sha256_file(path) for path in split_paths
        },
        "r0_r3_evaluation_json_sha256": {
            str(path.relative_to(ROOT)): sha256_file(path) for path in evaluation_paths
        },
        "strict_regression": {
            "path": str(strict_path.relative_to(ROOT)),
            "sha256": sha256_file(strict_path),
            "result": strict_result,
        },
        "decision": decision,
        "generated_files": {
            str(path.relative_to(ROOT)): {
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            }
            for path in sorted(generated_paths)
        },
    }
    write_json(output_dir / "manifest.json", manifest)
    print(json.dumps({
        "output_dir": str(output_dir),
        "target_frames": len(target_records),
        "int8_cell_accuracy": condition_metrics(target_records)["cell_accuracy"],
        "p95_px": error_histogram["p95_px"],
        "previous_vs_current": previous_result["int8"],
        "raw_color_false_frames": len(false_frames),
        "sequence_activations_after_3_lock": len(activation_sequences),
        "strict_int8_cell_accuracy": strict_result["int8_cell_accuracy"],
        "branch": branch,
        "external_test_used": False,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
