#!/usr/bin/env python3
"""B→A v04 전달물을 생성기와 독립된 정수 연산으로 검증한다."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import torch


REPO_ROOT = Path(__file__).resolve().parent.parent

LAYERS = ("conv1", "conv2", "conv3", "conv4")
WEIGHT_SHAPES = {
    "conv1": (8, 2, 3, 3),
    "conv2": (16, 8, 3, 3),
    "conv3": (32, 16, 3, 3),
    "conv4": (1, 32, 1, 1),
}
TENSOR_COUNTS = {
    "input_event.hex": 8192,
    "conv1_out.hex": 8192,
    "conv2_out.hex": 4096,
    "conv3_out.hex": 2048,
    "conv4_out.hex": 64,
}
REQUIRED_RESULT_FILES = (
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


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_hex_bytes(path: Path, expected_count: int) -> np.ndarray:
    raw = path.read_text(encoding="ascii")
    if not raw.endswith("\n"):
        raise AssertionError(f"마지막 newline 누락: {path}")
    lines = raw.splitlines()
    if len(lines) != expected_count:
        raise AssertionError(f"줄 수 불일치: {path} {len(lines)} != {expected_count}")
    if any(re.fullmatch(r"[0-9A-F]{2}", line) is None for line in lines):
        raise AssertionError(f"2자리 대문자 HEX 형식 오류: {path}")
    unsigned = np.asarray([int(line, 16) for line in lines], dtype=np.int16)
    return np.where(unsigned >= 128, unsigned - 256, unsigned).astype(np.int32)


def conv2d_exact(
    input_chw: np.ndarray,
    weight_oihw: np.ndarray,
    stride: int,
    padding: int,
) -> np.ndarray:
    padded = np.pad(
        input_chw,
        ((0, 0), (padding, padding), (padding, padding)),
        constant_values=0,
    )
    kernel = weight_oihw.shape[2]
    windows = np.lib.stride_tricks.sliding_window_view(
        padded,
        (kernel, kernel),
        axis=(1, 2),
    )[:, ::stride, ::stride, :, :]
    return np.einsum(
        "iyxkl,oikl->oyx",
        windows.astype(np.int64),
        weight_oihw.astype(np.int64),
        dtype=np.int64,
        optimize=True,
    )


def requantize_exact(accumulator: np.ndarray, multiplier: int, relu: bool) -> np.ndarray:
    product = accumulator * np.int64(multiplier)
    magnitude = np.abs(product)
    rounded = (magnitude + (1 << 23)) // (1 << 24)
    rounded = np.where(product < 0, -rounded, rounded)
    if relu:
        rounded = np.maximum(rounded, 0)
    return np.clip(rounded, 0 if relu else -128, 127).astype(np.int32)


def expected_members(root: Path, demo_only: bool = False) -> list[Path]:
    members = [
        *(root / "weights").glob("conv*_weight_int8.mem"),
        root / "weights/requant_M.mem",
        root / "weights/scales.json",
    ]
    if not demo_only:
        # FINAL 전달물은 packaging 단계가 checkpoint 사본을 전달물 안에 넣는다.
        members.append(root / "weights/tiny_cnn_fp32_model_v04.pt")
    members = sorted(members, key=lambda path: str(path.relative_to(root)))
    for case_name in ("case00", "case01", "case02"):
        for file_name in (
            "input_event.hex",
            "conv1_out.hex",
            "conv2_out.hex",
            "conv3_out.hex",
            "conv4_out.hex",
            "result_xy.txt",
        ):
            members.append(root / "test_vectors" / case_name / file_name)
    members.append(root / "handoff/B_MODEL_HANDOFF.md")
    if not demo_only:
        # 아래 3종은 FINAL packaging 단계(package_v04_delivery.py)가 만드는 산출물이다.
        # DEMO_ONLY 전달물은 export 단계까지만 거치므로 애초에 존재하지 않는다.
        members.append(root / "handoff/B_TO_A_V05_RESPONSE_001.md")
        members.extend(root / "results" / name for name in REQUIRED_RESULT_FILES)
        members.append(root / "provenance/case00_source.npz")
    return members


def verify(root: Path, archive: Path, demo_only: bool = False) -> None:
    manifest = json.loads((root / "results/b_delivery_manifest.json").read_text())
    scales = json.loads((root / "weights/scales.json").read_text(encoding="utf-8"))
    versions = (
        scales["model_version"],
        scales["weight_version"],
        scales["golden_version"],
        scales["test_vector_version"],
    )
    # weight/golden/testvec 3종은 DEMO 여부와 무관하게 항상 정확히 일치를 요구한다.
    if versions[1:] != ("weight_v04", "golden_v04", "testvec_v04"):
        raise AssertionError(f"Version Lock 불일치: {versions}")
    model_version = versions[0]
    is_demo_label = model_version.startswith("model_v04_")
    if demo_only:
        if model_version != "model_v04" and not is_demo_label:
            raise AssertionError(f"Version Lock 불일치: {versions}")
        if is_demo_label and scales.get("demo_only") is not True:
            raise AssertionError(
                "DEMO 라벨인데 scales.json demo_only 가 true 가 아니다: "
                f"model_version={model_version!r} "
                f"demo_only={scales.get('demo_only')!r}"
            )
    elif model_version != "model_v04":
        raise AssertionError(f"Version Lock 불일치: {versions}")

    requant_lines = (root / "weights/requant_M.mem").read_text(encoding="ascii").splitlines()
    if len(requant_lines) != 4 or any(
        re.fullmatch(r"[0-9A-F]{8}", line) is None for line in requant_lines
    ):
        raise AssertionError("requant_M.mem 형식 오류")
    multipliers = dict(zip(LAYERS, (int(line, 16) for line in requant_lines)))

    if demo_only:
        # DEMO_ONLY 전달물에는 checkpoint 사본이 없다. Manifest 가 지목한 저장소
        # 원본을 읽어 checkpoint→Weight 재계산 대조를 FINAL 과 동일하게 수행한다.
        checkpoint_path = REPO_ROOT / manifest["checkpoint_path"]
    else:
        checkpoint_path = root / "weights/tiny_cnn_fp32_model_v04.pt"
    checkpoint = torch.load(
        checkpoint_path,
        map_location="cpu",
        weights_only=False,
    )
    if checkpoint.get("model_version") != "model_v04":
        raise AssertionError("checkpoint model_version 불일치")

    weights: dict[str, np.ndarray] = {}
    for layer_name in LAYERS:
        shape = WEIGHT_SHAPES[layer_name]
        count = math.prod(shape)
        delivered = read_hex_bytes(
            root / f"weights/{layer_name}_weight_int8.mem",
            count,
        )
        weights[layer_name] = delivered.reshape(shape)

        fp32 = checkpoint["model_state_dict"][f"{layer_name}.weight"].numpy()
        weight_scale = float(np.max(np.abs(fp32))) / 127.0
        quantized = np.where(
            fp32 / weight_scale >= 0,
            np.floor(fp32 / weight_scale + 0.5),
            np.ceil(fp32 / weight_scale - 0.5),
        )
        quantized = np.clip(quantized, -127, 127).astype(np.int8).reshape(-1)
        if not np.array_equal(quantized.astype(np.int32), delivered):
            raise AssertionError(f"checkpoint→Weight 불일치: {layer_name}")

        layer = scales["layers"][layer_name]
        calculated_m = math.floor(
            (
                layer["input_scale"]
                * layer["weight_scale"]
                / layer["output_scale"]
            )
            * (1 << 24)
            + 0.5
        )
        if calculated_m != layer["multiplier"] or calculated_m != multipliers[layer_name]:
            raise AssertionError(f"Multiplier 불일치: {layer_name}")

    case_results: dict[str, dict[str, int]] = {}
    for case_name in ("case00", "case01", "case02"):
        case_dir = root / "test_vectors" / case_name
        current = read_hex_bytes(
            case_dir / "input_event.hex",
            TENSOR_COUNTS["input_event.hex"],
        ).reshape(2, 64, 64)
        for layer_name in LAYERS:
            layer = scales["layers"][layer_name]
            accumulator = conv2d_exact(
                current,
                weights[layer_name],
                int(layer["stride"]),
                int(layer["pad"]),
            )
            current = requantize_exact(
                accumulator,
                multipliers[layer_name],
                bool(layer["relu"]),
            )
            expected = read_hex_bytes(
                case_dir / f"{layer_name}_out.hex",
                TENSOR_COUNTS[f"{layer_name}_out.hex"],
            ).reshape(current.shape)
            if not np.array_equal(current, expected):
                first = tuple(np.argwhere(current != expected)[0])
                raise AssertionError(
                    f"Golden 불일치: {case_name}/{layer_name}/{first}"
                )

        flat_index = int(np.argmax(current.reshape(-1)))
        heatmap_y, heatmap_x = divmod(flat_index, 8)
        result = {
            "heatmap_x": heatmap_x,
            "heatmap_y": heatmap_y,
            "target_x": heatmap_x * 8 + 4,
            "target_y": heatmap_y * 8 + 4,
            "target_score": int(current.reshape(-1)[flat_index]),
        }
        result_lines = (case_dir / "result_xy.txt").read_text(encoding="ascii").splitlines()
        parsed = {line.split()[0]: int(line.split()[1]) for line in result_lines}
        if len(result_lines) != 5 or parsed != result:
            raise AssertionError(f"result_xy 불일치: {case_name}")
        case_results[case_name] = result

    if not demo_only and (
        re.fullmatch(r"[0-9a-f]{40}", str(manifest.get("b_repo_commit", ""))) is None
    ):
        # b_repo_commit 은 FINAL packaging 단계에서 기록된다.
        raise AssertionError("B repo commit hash 형식 오류")
    if manifest["case_results"] != case_results:
        raise AssertionError("Manifest case_results 불일치")
    manifest_hashes = {item["path"]: item["sha256"] for item in manifest["files"]}

    manifest_members = [root / item["path"] for item in manifest["files"]]
    required_members = expected_members(root, demo_only=demo_only)
    missing_required = [
        path for path in required_members if path not in manifest_members
    ]
    if missing_required:
        raise AssertionError(f"필수 전달 파일 누락: {missing_required[0]}")
    manifest_path = root / "results/b_delivery_manifest.json"
    # FINAL ZIP 은 manifest 자신을 포함한다. DEMO_ONLY ZIP 은 export 단계 산출물이라
    # manifest 가 ZIP 바깥에 있다.
    members = (
        list(manifest_members) if demo_only else [*manifest_members, manifest_path]
    )
    member_names = [str(path.relative_to(root)) for path in members]
    with ZipFile(archive) as zip_file:
        if sorted(zip_file.namelist()) != sorted(member_names):
            raise AssertionError("ZIP 파일 목록 불일치")
        for path, name in zip(members, member_names):
            if zip_file.read(name) != path.read_bytes():
                raise AssertionError(f"ZIP과 작업 파일 불일치: {name}")
            if path != manifest_path and manifest_hashes.get(name) != sha256(path):
                raise AssertionError(f"Manifest checksum 불일치: {name}")

    sidecar = archive.with_suffix(archive.suffix + ".sha256")
    # sidecar 는 FINAL packaging 단계 산출물이다. DEMO 라도 있으면 그대로 검증한다.
    if sidecar.is_file() or not demo_only:
        if not sidecar.is_file():
            raise AssertionError(f"ZIP SHA sidecar 누락: {sidecar}")
        sidecar_fields = sidecar.read_text(encoding="ascii").split()
        if sidecar_fields != [sha256(archive), archive.name]:
            raise AssertionError("ZIP SHA sidecar 불일치")

    source = Path(manifest["case_sources"]["case00"])
    # DEMO_ONLY 는 case00 원본을 전달물에 복사하지 않고 저장소 경로를 기록한다.
    source_path = (REPO_ROOT / source) if demo_only else (root / source)
    with np.load(source_path, allow_pickle=False) as sample:
        source_chw = np.transpose(sample["input_tensor"], (2, 0, 1)).reshape(-1)
    delivered_input = read_hex_bytes(
        root / "test_vectors/case00/input_event.hex",
        TENSOR_COUNTS["input_event.hex"],
    )
    if not np.array_equal(source_chw.astype(np.int32), delivered_input):
        raise AssertionError("case00 CHW 변환/source provenance 불일치")

    print("[PASS] B delivery format / Version Lock / checksum")
    print("[PASS] checkpoint -> OIHW INT8 Weight / Q24 Multiplier")
    print("[PASS] case00~02 Conv1~4 Integer Golden bit-exact")
    print(f"[PASS] Argmax results: {case_results}")
    print(f"[PASS] ZIP {archive} ({len(member_names)} files)")
    if demo_only:
        print(f"[DEMO_ONLY] model_version={model_version} demo_only={scales.get('demo_only')!r}")
        print(f"[DEMO_ONLY] checkpoint={checkpoint_path}")
        for note in (
            "weights/tiny_cnn_fp32_model_v04.pt 전달물 사본 존재 검사 — "
            "대신 manifest.checkpoint_path 저장소 원본으로 Weight 재계산 대조를 수행했다.",
            "provenance/case00_source.npz 전달물 사본 존재 검사 — "
            "대신 manifest.case_sources.case00 저장소 원본과 CHW 바이트 대조를 수행했다.",
            "handoff/B_TO_A_V05_RESPONSE_001.md / results/model_v04_*.json 필수 파일 "
            "존재 검사 — FINAL packaging 단계 산출물이라 DEMO 전달물에 없다.",
            "manifest.b_repo_commit 40자리 hash 형식 검사 — FINAL packaging 단계에서 기록된다.",
            "ZIP 안에 b_delivery_manifest.json 포함 검사 — DEMO ZIP 은 export 단계 산출물이다.",
            "ZIP .sha256 sidecar 검사 — 파일이 없어 건너뛰었다(있으면 그대로 검증한다).",
        ):
            print(f"[DEMO_ONLY][SKIPPED-FINAL-ONLY] {note}")


def main() -> None:
    parser = argparse.ArgumentParser(description="B→A v04 전달물 독립 검증")
    parser.add_argument(
        "--root", type=Path, default=Path("results/v04_delivery_staging")
    )
    parser.add_argument(
        "--archive",
        type=Path,
        default=Path("results/b_deliver_v04.zip"),
    )
    parser.add_argument(
        "--demo-only",
        action="store_true",
        help=(
            "DEMO_ONLY 전달물을 검증한다. model_version 만 DEMO 라벨(model_v04_*)을 "
            "허용하고, FINAL packaging 단계 산출물 존재 검사를 건너뛴다. Golden "
            "bit-exact / Weight 재계산 / requant Q24 검증은 그대로 수행한다."
        ),
    )
    args = parser.parse_args()
    verify(args.root.resolve(), args.archive.resolve(), demo_only=args.demo_only)


if __name__ == "__main__":
    main()
