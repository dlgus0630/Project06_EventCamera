#!/usr/bin/env python3
"""Build the isolated model_v04 Weight/Golden/Handoff delivery package."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np

from dataset import inspect_dataset_directory, inspect_no_target_directory
from export_b_delivery import (
    LAYERS,
    SHIFT_BITS,
    build_boundary_case_tensor,
    build_quantization,
    build_result_summary,
    build_scales_json,
    load_input_tensor,
    load_model,
    run_integer_inference,
    save_result_text,
    write_hex_lines,
    write_json,
    write_text,
)
from v04_retrain_contract import (
    EXISTING_NO_TARGET_DIRECTORY,
    EXISTING_TARGET_DIRECTORY,
    NO_TARGET_DIRECTORY,
    ROOT,
    TARGET_DIRECTORY,
    assert_external_sessions_absent,
    manifest_samples,
    sample_path_index,
    sha256_file,
)


REQUIRED_RESULTS = (
    "model_v04_split.json",
    "model_v04_train_history.json",
    "model_v04_fp32_accuracy_report.md",
    "model_v04_int8_accuracy.json",
    "model_v04_score_th_calibration.json",
    "model_v04_score_th_calibration_report.md",
    "model_v04_temporal_external_eval.json",
    "model_v04_temporal_external_eval.csv",
    "model_v04_dataset_manifest.json",
)


def copy_file(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise FileExistsError(f"전달 staging 파일이 이미 있습니다: {destination}")
    shutil.copy2(source, destination)


def write_case(case_dir: Path, tensor: np.ndarray, quantization) -> dict[str, int]:
    outputs = run_integer_inference(tensor, quantization)
    write_hex_lines(case_dir / "input_event.hex", np.transpose(tensor, (2, 0, 1)))
    for layer in LAYERS:
        write_hex_lines(case_dir / f"{layer}_out.hex", outputs[layer])
    result = build_result_summary(outputs["conv4"])
    save_result_text(case_dir / "result_xy.txt", result)
    return result


def zip_entry(archive: ZipFile, path: str, data: bytes) -> None:
    info = ZipInfo(path, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = ZIP_DEFLATED
    info.external_attr = 0o100644 << 16
    archive.writestr(info, data)


def main() -> None:
    parser = argparse.ArgumentParser(description="model_v04 최종 전달 ZIP 생성")
    parser.add_argument(
        "--staging-root",
        type=Path,
        default=Path("results/v04_delivery_staging"),
    )
    parser.add_argument(
        "--archive",
        type=Path,
        default=Path("results/b_deliver_v04.zip"),
    )
    args = parser.parse_args()
    staging = ROOT / args.staging_root
    archive_path = ROOT / args.archive
    sidecar_path = archive_path.with_suffix(archive_path.suffix + ".sha256")
    if staging.exists() or archive_path.exists() or sidecar_path.exists():
        raise FileExistsError(
            "FINAL 전달물 재생성을 막기 위해 기존 staging/ZIP/sidecar를 "
            "덮어쓰지 않습니다."
        )
    repository_status = subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=normal"],
        cwd=ROOT,
        text=True,
    ).strip()
    if repository_status:
        raise RuntimeError(
            "B repo commit을 전달물에 고정하려면 먼저 코드와 최종 결과를 "
            "commit해야 합니다. 작업 트리가 깨끗하지 않습니다."
        )
    b_repo_commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()

    checkpoint_path = ROOT / "weights/tiny_cnn_fp32_model_v04.pt"
    split_path = ROOT / "results/model_v04_split.json"
    calibration_path = ROOT / "results/model_v04_score_th_calibration.json"
    checkpoint, model = load_model(checkpoint_path)
    split = json.loads(split_path.read_text(encoding="utf-8"))
    json.loads(calibration_path.read_text(encoding="utf-8"))
    external = json.loads(
        (ROOT / "results/model_v04_temporal_external_eval.json")
        .read_text(encoding="utf-8")
    )
    int8 = json.loads(
        (ROOT / "results/model_v04_int8_accuracy.json").read_text(encoding="utf-8")
    )
    dataset_manifest = json.loads(
        (ROOT / "results/model_v04_dataset_manifest.json").read_text(
            encoding="utf-8"
        )
    )
    if checkpoint.get("model_version") != "model_v04":
        raise RuntimeError("최종 checkpoint가 model_v04가 아닙니다.")
    if split.get("test_status") != "EVALUATED_ONCE_FINAL":
        raise RuntimeError("최종 strict Test 상태가 아닙니다.")
    if external.get("status") != "PASS":
        raise RuntimeError("외부 540 Test가 PASS가 아니므로 FINAL 패키징하지 않습니다.")

    targets = []
    no_targets = []
    for directory in (EXISTING_TARGET_DIRECTORY, TARGET_DIRECTORY):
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
    target_by_path = sample_path_index(targets)
    no_target_by_path = sample_path_index(no_targets)
    calibration_samples = manifest_samples(
        target_by_path, split["splits"]["train"], "Calibration target"
    )
    mode = str(split["calibration_mode"])
    if mode == "target_plus_motion_negative":
        calibration_samples.extend(
            manifest_samples(
                no_target_by_path,
                split["no_target_splits"]["train"],
                "Calibration no-target",
            )
        )
    quantization = build_quantization(model, calibration_samples)

    weights_dir = staging / "weights"
    test_vectors_dir = staging / "test_vectors"
    results_dir = staging / "results"
    handoff_dir = staging / "handoff"
    provenance_dir = staging / "provenance"
    staging.mkdir(parents=True)
    copy_file(checkpoint_path, weights_dir / checkpoint_path.name)
    for layer in LAYERS:
        write_hex_lines(
            weights_dir / f"{layer}_weight_int8.mem",
            quantization[layer].weight.reshape(-1),
        )
    write_text(
        weights_dir / "requant_M.mem",
        "\n".join(
            f"{int(quantization[layer].multiplier):08X}" for layer in LAYERS
        )
        + "\n",
    )
    write_json(weights_dir / "scales.json", build_scales_json(quantization))

    score_th = int(split["validation_selected_score_th"])
    test_samples = manifest_samples(
        target_by_path, split["splits"]["test"], "Strict Test target"
    )
    case00_source = None
    case00_result = None
    for sample in sorted(
        test_samples,
        key=lambda item: (
            abs(item.target_x - 32) + abs(item.target_y - 32),
            item.sample_index,
        ),
    ):
        tensor = load_input_tensor(sample.path)
        result = build_result_summary(
            run_integer_inference(tensor, quantization)["conv4"]
        )
        if (
            (result["heatmap_x"], result["heatmap_y"])
            == (sample.heatmap_x, sample.heatmap_y)
            and result["target_score"] > score_th
        ):
            case00_source = sample
            case00_result = write_case(
                test_vectors_dir / "case00", tensor, quantization
            )
            break
    if case00_source is None or case00_result is None:
        raise RuntimeError("고정 SCORE_TH를 통과하는 정확한 case00을 찾지 못했습니다.")
    copy_file(case00_source.path, provenance_dir / "case00_source.npz")
    case01_result = write_case(
        test_vectors_dir / "case01",
        build_boundary_case_tensor(),
        quantization,
    )
    case02_result = write_case(
        test_vectors_dir / "case02",
        np.zeros((64, 64, 2), dtype=np.int8),
        quantization,
    )
    if case02_result["target_score"] != 0:
        raise RuntimeError("case02 zero-input score가 0이 아닙니다.")

    for name in REQUIRED_RESULTS:
        copy_file(ROOT / "results" / name, results_dir / name)
    handoff_text = f"""# B Model Handoff — model_v04

- MODEL / WEIGHT / GOLDEN / TESTVEC: `model_v04 / weight_v04 / golden_v04 / testvec_v04`
- Architecture: TinyCNN 4-Layer, 5,936 parameters, bias 없음
- Input: 64×64×2 signed INT8, HWC NPZ → NPU CHW
- Calibration: `{mode}`
- Fixed SCORE_TH: `{score_th}`
- Fixed Gate N/R: `{split['validation_selected_gate']['consecutive_frames']}` / `{split['validation_selected_gate']['radius_px']} px`
- Strict INT8 Cell Accuracy: `{float(int8['int8_cell_accuracy'])*100:.2f}%`
- Strict INT8 Mean MAE: `{float(int8['int8_target_mean_mae_px']):.3f} px`
- FP32/INT8 Agreement: `{float(int8['fp32_int8_cell_agreement'])*100:.2f}%`
- External AUC: `{float(external['score_metrics']['score_auc']):.6f}`
- External TPR/FPR: `{float(external['score_metrics']['tpr']):.6f}` / `{float(external['score_metrics']['fpr']):.6f}`
- External Target Cell Accuracy: `{float(external['score_metrics']['target_cell_accuracy'])*100:.2f}%`
- External Gate Status: `{external['status']}`
- B repo commit: `{b_repo_commit}`
- Rounding: ties away from zero, Requant Q{SHIFT_BITS}
- Argmax: YX Raster FIRST_MAX

Known limitation은 `results/model_v04_temporal_external_eval.json`의 최종 실측치를
기준으로 판단하며 외부 Test 결과를 본 뒤 Hyperparameter를 다시 고르지 않았다.
"""
    write_text(handoff_dir / "B_MODEL_HANDOFF.md", handoff_text)
    response_text = f"""# B → A 회신 #001 (v05 라운드)

[Dataset]
새 target Train/Validation       {dataset_manifest['target_split_counts']['train']} / {dataset_manifest['target_split_counts']['validation']}
새 no-target Train/Validation    {dataset_manifest['no_target_split_counts']['train']} / {dataset_manifest['no_target_split_counts']['validation']}
Session 누수                     {dataset_manifest['session_leak_count']} / {len(dataset_manifest['session_summaries'])}
V04 외부 540 학습 사용           {dataset_manifest['v04_external_test_training_use_count']}
Laser 기반 Label                 {dataset_manifest['laser_label_count']}

[Strict Test]
FP32 Cell Accuracy               {float(int8['fp32_cell_accuracy'])*100:.2f} %
INT8 Cell Accuracy               {float(int8['int8_cell_accuracy'])*100:.2f} %
INT8 Mean MAE                    {float(int8['int8_target_mean_mae_px']):.3f} px
FP32/INT8 Agreement              {float(int8['fp32_int8_cell_agreement'])*100:.2f} %

[Temporal External Test]
고정 SCORE_TH                    {score_th}
AUC                              {float(external['score_metrics']['score_auc']):.6f}
TPR / FPR                        {float(external['score_metrics']['tpr']):.6f} / {float(external['score_metrics']['fpr']):.6f}
Target Cell Accuracy             {float(external['score_metrics']['target_cell_accuracy'])*100:.2f} %
Position median / p95            {external['score_metrics']['position_error_median_px']} / {external['score_metrics']['position_error_p95_px']} px
Gate N / R                       {external['gate']['consecutive_frames']} / {external['gate']['radius_px']} px
No-target false sequence         {external['gate']['no_target_false_sequence_count']} / 3
Target acquired sequence         {external['gate']['target_acquired_sequence_count']} / 3
First pass frame                 {' / '.join(str(v) for v in external['gate']['first_pass_frames'])}

[Version]
MODEL / WEIGHT / GOLDEN / TV     v04 / v04 / v04 / v04
B commit                         {b_repo_commit}
ZIP SHA-256                      adjacent b_deliver_v04.zip.sha256 sidecar

[판정]
☒ 통과 — 전달물 16종 첨부
□ 미통과 — 실패 수치와 다음 후보 계획 첨부
"""
    write_text(handoff_dir / "B_TO_A_V05_RESPONSE_001.md", response_text)

    files = sorted(
        path
        for path in staging.rglob("*")
        if path.is_file()
    )
    manifest = {
        "document_id": "B_DELIVERY_MANIFEST_MODEL_V04_001",
        "model_version": "model_v04",
        "weight_version": "weight_v04",
        "golden_version": "golden_v04",
        "test_vector_version": "testvec_v04",
        "b_repo_commit": b_repo_commit,
        "score_th": score_th,
        "calibration_mode": mode,
        "case_sources": {
            "case00": "provenance/case00_source.npz",
            "case01": "synthetic_boundary_corner",
            "case02": "synthetic_zero_input",
        },
        "case_results": {
            "case00": case00_result,
            "case01": case01_result,
            "case02": case02_result,
        },
        "files": [
            {
                "path": path.relative_to(staging).as_posix(),
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            }
            for path in files
        ],
    }
    manifest_path = results_dir / "b_delivery_manifest.json"
    write_json(manifest_path, manifest)
    all_files = sorted(path for path in staging.rglob("*") if path.is_file())
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(archive_path, "w") as archive:
        for path in all_files:
            zip_entry(
                archive,
                path.relative_to(staging).as_posix(),
                path.read_bytes(),
            )
    digest = sha256_file(archive_path)
    sidecar_path.write_text(
        f"{digest}  {archive_path.name}\n",
        encoding="ascii",
    )
    print(f"[PASS] model_v04 delivery staging: {staging}")
    print(f"[PASS] ZIP: {archive_path}")
    print(f"SHA256 {digest}")


if __name__ == "__main__":
    main()
