#!/usr/bin/env python3
"""Run the minimum V06 R0/R1/R2 candidate set after dataset gates pass."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

from prepare_v06_qat_scales import prepare as prepare_qat_scales
from v04_retrain_contract import ROOT, verify_external_lock


DEFAULT_DATASET_ROOT = ROOT / "ai/v06_dataset_private"
DEFAULT_SESSION_SELECTION = ROOT / "ai/v06_selected_sessions.json"
RESULT_ROOT = Path("results/v06_candidates")
WEIGHT_ROOT = Path("weights/v06_candidates")
DEFAULT_QAT_SCALES = Path("results/v06_candidates/qat_scales_target_plus_motion_negative.json")


def load_session_selection(path: Path) -> tuple[set[str], dict[str, object]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("external_test_used") is not False:
        raise RuntimeError("V06 Session 선택 목록은 external_test_used=false여야 합니다.")
    if payload.get("test"):
        raise RuntimeError("R0/R1/R2 Session 선택 목록에 test가 포함될 수 없습니다.")
    selected_by_split = {
        split: [str(session_id) for session_id in payload.get(split, [])]
        for split in ("train", "validation")
    }
    selected = set(selected_by_split["train"] + selected_by_split["validation"])
    if len(selected) != sum(len(values) for values in selected_by_split.values()):
        raise RuntimeError("V06 Session 선택 목록에 중복 session_id가 있습니다.")
    if not selected:
        raise RuntimeError("V06 Session 선택 목록이 비어 있습니다.")
    return selected, payload


def load_inventory(
    dataset_root: Path,
    selected_session_ids: set[str],
    selection_payload: dict[str, object],
) -> dict[str, object]:
    manifests = []
    for path in sorted(dataset_root.glob("*/dataset_manifest.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        if str(payload["session_id"]) not in selected_session_ids:
            continue
        payload["manifest_path"] = path
        manifests.append(payload)
    if not manifests:
        raise RuntimeError("V06 Offline Builder Dataset이 없습니다. 먼저 재촬영/Builder를 실행하세요.")
    if any(manifest["capture_split"] == "test" for manifest in manifests):
        raise RuntimeError("R0/R1/R2 입력에 test split이 포함됐습니다.")
    expected_split_by_id = {
        str(session_id): split
        for split in ("train", "validation")
        for session_id in selection_payload.get(split, [])
    }
    for manifest in manifests:
        session_id = str(manifest["session_id"])
        actual_split = str(manifest["capture_split"])
        if expected_split_by_id[session_id] != actual_split:
            raise RuntimeError(
                f"선택 목록과 Builder split 불일치: {session_id} "
                f"expected={expected_split_by_id[session_id]} actual={actual_split}"
            )
    discovered_session_ids = {str(manifest["session_id"]) for manifest in manifests}
    missing_session_ids = sorted(selected_session_ids - discovered_session_ids)
    if missing_session_ids:
        raise RuntimeError(f"선택했지만 Builder 결과가 없는 Session: {missing_session_ids}")

    records = []
    session_ids = set()
    for manifest in manifests:
        session_id = str(manifest["session_id"])
        if session_id in session_ids:
            raise RuntimeError(f"중복 session_id: {session_id}")
        session_ids.add(session_id)
        quality_path = Path(manifest["manifest_path"]).parent / "frame_quality.json"
        frame_records = json.loads(quality_path.read_text(encoding="utf-8"))
        eligible = [record for record in frame_records if record["eligible"]]
        if not eligible:
            raise RuntimeError(f"유효 Sample이 없는 Session: {session_id}")
        sample_kind = str(eligible[0]["label_source"])
        if any(str(record["label_source"]) != sample_kind for record in eligible):
            raise RuntimeError(f"Target/No-target이 한 Session에 섞였습니다: {session_id}")
        records.append(
            {
                "session_id": session_id,
                "capture_split": manifest["capture_split"],
                "sample_kind": sample_kind,
                "camera_motion": eligible[0]["camera_motion"],
                "sample_count": manifest["saved_sample_count"],
                "dataset_directory": str(Path(manifest["manifest_path"]).parent),
            }
        )

    target = [record for record in records if record["sample_kind"] == "TARGET_MARKER"]
    no_target = [record for record in records if record["sample_kind"] == "NO_TARGET"]
    for split in ("train", "validation"):
        target_split = [record for record in target if record["capture_split"] == split]
        no_target_split = [record for record in no_target if record["capture_split"] == split]
        if len(target_split) < 4:
            raise RuntimeError(f"V06 Target {split}은 TP-T1~T4 최소 4 Session이 필요합니다.")
        if not no_target_split:
            raise RuntimeError(f"V06 No-target {split} Session이 없습니다.")
        target_motion = {
            "fixed" if record["camera_motion"] == "fixed" else "moving"
            for record in target_split
        }
        no_target_motion = {
            "fixed" if record["camera_motion"] == "fixed" else "moving"
            for record in no_target_split
        }
        if target_motion != {"fixed", "moving"}:
            raise RuntimeError(f"V06 Target {split}에 fixed/moving Camera가 모두 필요합니다.")
        if "moving" not in no_target_motion:
            raise RuntimeError(f"V06 No-target {split}에 camera-motion 표적 부재가 필요합니다.")

    split_kind_counts = Counter(
        f"{record['capture_split']}:{record['sample_kind']}" for record in records
    )
    return {
        "selection_id": selection_payload.get("selection_id"),
        "selected_session_ids": sorted(selected_session_ids),
        "sessions": records,
        "session_count": len(records),
        "split_kind_session_counts": dict(sorted(split_kind_counts.items())),
        "external_test_used": False,
    }


def dataset_arguments(inventory: dict[str, object]) -> list[str]:
    target_directories = [
        record["dataset_directory"]
        for record in inventory["sessions"]
        if record["sample_kind"] == "TARGET_MARKER"
    ]
    no_target_directories = [
        record["dataset_directory"]
        for record in inventory["sessions"]
        if record["sample_kind"] == "NO_TARGET"
    ]
    arguments = ["--dataset-dir", target_directories[0]]
    for directory in target_directories[1:]:
        arguments.extend(["--additional-dataset-dir", directory])
    arguments.extend(["--no-target-dir", no_target_directories[0]])
    for directory in no_target_directories[1:]:
        arguments.extend(["--additional-no-target-dir", directory])
    return arguments


def command_for(
    candidate: str,
    inventory: dict[str, object],
    qat_scales: Path,
    epochs: int,
) -> list[str]:
    if candidate not in {
        "r0_random_exact",
        "r1_v03_exact",
        "r2_random_soft_qat",
        "r3_r1_exact_qat",
    }:
        raise ValueError(f"알 수 없는 V06 후보: {candidate}")
    command = [
        sys.executable,
        "ai/train.py",
        *dataset_arguments(inventory),
        "--loss",
        "hybrid",
        "--localization-weight",
        "8",
        "--score-weight",
        "1",
        "--positive-margin",
        "1",
        "--negative-margin",
        "0.5",
        "--selection-mode",
        "v06_pareto",
        "--selection-auc-weight",
        "0",
        "--learning-rate",
        "0.00005" if candidate == "r3_r1_exact_qat" else "0.0002",
        "--epochs",
        str(epochs),
        "--patience",
        str(epochs),
        "--seed",
        "42",
        "--split-strategy",
        "session",
        "--samples-per-cell",
        "0",
        "--min-active-pixels",
        "1",
        "--max-active-pixels",
        "8192",
        "--min-target-positive-pixels",
        "0",
        "--min-target-event-pixels",
        "0",
        "--min-target-event-ratio",
        "0",
        "--no-require-target-positive-argmax",
        "--argmax-diagnostic-only",
        "--balance-train-classes",
        "--no-evaluate-test",
        "--no-freeze-backbone",
        "--augment-train-d4",
        "--output-model",
        str(WEIGHT_ROOT / f"{candidate}.pt"),
        "--pareto-output-dir",
        str(WEIGHT_ROOT / f"{candidate}_pareto"),
        "--split-manifest",
        str(RESULT_ROOT / f"{candidate}_split.json"),
        "--history-output",
        str(RESULT_ROOT / f"{candidate}_history.json"),
        "--report-output",
        str(RESULT_ROOT / f"{candidate}_report.md"),
    ]
    if candidate == "r1_v03_exact":
        command.extend(["--init-checkpoint", "weights/tiny_cnn_fp32_model_v03.pt"])
    elif candidate == "r3_r1_exact_qat":
        command.extend(
            ["--init-checkpoint", str(WEIGHT_ROOT / "r1_v03_exact.pt")]
        )
    else:
        command.append("--random-init")
    if candidate == "r2_random_soft_qat":
        command.extend(
            [
                "--distance-aware-neighbor-weight",
                "0.25",
                "--rtl-fake-quant-scales",
                str(qat_scales),
            ]
        )
    elif candidate == "r3_r1_exact_qat":
        command.extend(["--rtl-fake-quant-scales", str(qat_scales)])
    return command


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="V06 R0/R1/R2 Validation-only 학습")
    parser.add_argument("--dataset-root", type=Path, default=DEFAULT_DATASET_ROOT)
    parser.add_argument(
        "--session-selection", type=Path, default=DEFAULT_SESSION_SELECTION
    )
    parser.add_argument("--qat-scales", type=Path, default=DEFAULT_QAT_SCALES)
    parser.add_argument(
        "--candidate",
        choices=(
            "all",
            "r0_random_exact",
            "r1_v03_exact",
            "r2_random_soft_qat",
            "r3_r1_exact_qat",
        ),
        default="all",
    )
    parser.add_argument("--epochs", type=int, default=200)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.epochs < 2:
        raise ValueError("V06 Pareto 보존을 위해 epochs는 2 이상이어야 합니다.")
    lock = verify_external_lock()
    if int(lock["sample_count"]) != 540:
        raise RuntimeError("외부 Test Lock 540개가 유지되지 않았습니다.")
    selected_session_ids, selection_payload = load_session_selection(args.session_selection)
    inventory = load_inventory(
        args.dataset_root,
        selected_session_ids=selected_session_ids,
        selection_payload=selection_payload,
    )
    RESULT_ROOT.mkdir(parents=True, exist_ok=True)
    WEIGHT_ROOT.mkdir(parents=True, exist_ok=True)
    (RESULT_ROOT / "dataset_inventory.json").write_text(
        json.dumps(inventory, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    candidates = (
        (
            "r0_random_exact",
            "r1_v03_exact",
            "r2_random_soft_qat",
            "r3_r1_exact_qat",
        )
        if args.candidate == "all"
        else (args.candidate,)
    )
    for candidate in candidates:
        if candidate in {"r2_random_soft_qat", "r3_r1_exact_qat"} and not args.qat_scales.is_file():
            print(
                "[QAT SCALE] R0 Train split으로 target-only / "
                "target+motion-negative calibration 비교"
            )
            if not args.dry_run:
                prepare_qat_scales(
                    WEIGHT_ROOT / "r0_random_exact.pt",
                    RESULT_ROOT / "r0_random_exact_split.json",
                    args.qat_scales.parent,
                )
            else:
                print(f"[DRY-RUN] 생성 예정: {args.qat_scales}")
        command = command_for(candidate, inventory, args.qat_scales, args.epochs)
        print(f"[{candidate}] Test=LOCKED / argmax=diagnostic-only / selection=Pareto")
        print(" ".join(command))
        if not args.dry_run:
            subprocess.run(command, cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
