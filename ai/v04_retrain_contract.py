#!/usr/bin/env python3
"""Shared, immutable contracts for A's model_v04 retraining request."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


ROOT = Path(__file__).resolve().parents[1]
MODEL_VERSION = "model_v04"
COLLECTION_VERSION = "v04_retrain_1"
TARGET_DIRECTORY = ROOT / "ai/dataset_samples_target_v04_private"
RELAXED_D1_TARGET_DIRECTORY = (
    ROOT / "ai/dataset_samples_target_v04_relaxed_d1_private"
)
# A_TO_B_V05_TRAINING_GATE_APPROVAL_001 §2는 d>=2를 아직 승인하지 않았다.
# 아래 경로는 승인 요청의 근거를 만들기 위한 사전 실험 전용이며, A 승인 전에는
# 납품 후보 학습이나 model_v04 정본 weight 승격에 사용하지 않는다.
PREAPPROVAL_D3_TARGET_DIRECTORY = (
    ROOT / "ai/dataset_samples_target_v04_preapproval_relaxed_private"
)
NO_TARGET_DIRECTORY = ROOT / "ai/no_target_samples_v04_private"
EXISTING_TARGET_DIRECTORY = ROOT / "ai/dataset_samples_target_v03_strict"
EXISTING_NO_TARGET_DIRECTORY = ROOT / "ai/no_target_samples_v03"
EXTERNAL_SEQUENCE_DIRECTORY = ROOT / "ai/temporal_sequences_v03_private"
GATE_VALIDATION_DIRECTORY = ROOT / "ai/temporal_gate_validation_v04_private"
EXTERNAL_LOCK_PATH = ROOT / "results/model_v04_external_test_lock.json"
V03_CHECKPOINT = ROOT / "weights/tiny_cnn_fp32_model_v03.pt"


@dataclass(frozen=True)
class CaptureSessionSpec:
    session_id: str
    kind: str
    split: str
    minimum_samples: int
    minimum_per_cell: int
    condition: str
    save_cooldown_frames: int = 3


RELAXED_D1_SESSION = CaptureSessionSpec(
    "v04_target_train_relaxed_d1",
    "target",
    "train",
    256,
    4,
    (
        "blue marker; training-only relaxed-d1; continuous horizontal vertical "
        "diagonal motion; slow medium fast; no laser"
    ),
    save_cooldown_frames=1,
)


# 사전 실험 전용 Session. TARGET_SESSIONS/ALL_SESSIONS/SESSION_BY_ID/
# NO_TARGET_SESSIONS 에 넣지 않는다. 납품 검증기가 이 Session을 자동으로
# 요구하거나 후보 학습에 끌어가면 안 되기 때문이다.
PREAPPROVAL_D3_SESSION = CaptureSessionSpec(
    "v04_target_train_preapproval_relaxed",
    "target",
    "train",
    512,
    8,
    (
        "blue marker; pre-approval relaxed ratio 0.03 and distance <=3; "
        "continuous horizontal vertical diagonal motion; slow medium fast; "
        "no laser"
    ),
    save_cooldown_frames=1,
)


TARGET_SESSIONS = (
    CaptureSessionSpec(
        "v04_target_train_a", "target", "train", 256, 4,
        "blue marker; horizontal motion; hand and white-object distractors",
    ),
    CaptureSessionSpec(
        "v04_target_train_b", "target", "train", 256, 4,
        "blue marker; vertical and diagonal motion; shadow distractor",
    ),
    CaptureSessionSpec(
        "v04_target_train_c", "target", "train", 256, 4,
        "blue marker; slow medium fast motion; multiple distractors",
    ),
    CaptureSessionSpec(
        "v04_target_train_continuous_extra",
        "target",
        "train",
        256,
        4,
        (
            "blue marker; continuous horizontal vertical diagonal motion; "
            "slow medium fast transitions; hand white-object shadow distractors"
        ),
        save_cooldown_frames=1,
    ),
    CaptureSessionSpec(
        "v04_target_validation", "target", "validation", 256, 4,
        "blue marker; all motion modes; different time and reinstalled setup",
    ),
)

NO_TARGET_SESSIONS = (
    CaptureSessionSpec(
        "v04_nt_train_hand", "no-target", "train", 120, 0,
        "no blue marker and no laser; continuous hand motion",
    ),
    CaptureSessionSpec(
        "v04_nt_train_white_object", "no-target", "train", 120, 0,
        "no blue marker and no laser; white-object motion",
    ),
    CaptureSessionSpec(
        "v04_nt_train_shadow_background", "no-target", "train", 120, 0,
        "no blue marker and no laser; shadow and background motion",
    ),
    CaptureSessionSpec(
        "v04_nt_train_cable_small_object", "no-target", "train", 120, 0,
        "no blue marker and no laser; cable and small-object motion",
    ),
    CaptureSessionSpec(
        "v04_nt_train_lighting_reflection", "no-target", "train", 120, 0,
        "no blue marker and no laser; lighting change and reflection",
    ),
    CaptureSessionSpec(
        "v04_nt_train_multiple_objects", "no-target", "train", 120, 0,
        "no blue marker and no laser; multiple non-target objects",
    ),
    CaptureSessionSpec(
        "v04_nt_train_combined_motion_extra",
        "no-target",
        "train",
        240,
        0,
        (
            "no blue marker and no laser; continuous hand white-object shadow "
            "cable reflection and multiple-object motion"
        ),
        save_cooldown_frames=1,
    ),
    CaptureSessionSpec(
        "v04_nt_validation_hand_white", "no-target", "validation", 90, 0,
        "no blue marker and no laser; hand and white object; different setup",
    ),
    CaptureSessionSpec(
        "v04_nt_validation_shadow_lighting", "no-target", "validation", 90, 0,
        "no blue marker and no laser; shadow and lighting; different setup",
    ),
    CaptureSessionSpec(
        "v04_nt_validation_multiple_objects", "no-target", "validation", 90, 0,
        "no blue marker and no laser; multiple objects; different setup",
    ),
)

ALL_SESSIONS = TARGET_SESSIONS + NO_TARGET_SESSIONS
SESSION_BY_ID = {spec.session_id: spec for spec in ALL_SESSIONS}

GATE_VALIDATION_SESSIONS = {
    "v04_gate_val_nt_hand_white": (
        "no-target",
        "no blue marker and no laser; contiguous hand and white-object motion",
    ),
    "v04_gate_val_nt_shadow_lighting": (
        "no-target",
        "no blue marker and no laser; contiguous shadow and lighting change",
    ),
    "v04_gate_val_nt_multiple_objects": (
        "no-target",
        "no blue marker and no laser; contiguous multiple-object motion",
    ),
    "v04_gate_val_tgt_horizontal": (
        "target",
        "blue marker; contiguous horizontal motion with distractors",
    ),
    "v04_gate_val_tgt_vertical_diagonal": (
        "target",
        "blue marker; contiguous vertical and diagonal motion with distractors",
    ),
    "v04_gate_val_tgt_speed_change": (
        "target",
        "blue marker; contiguous speed changes with distractors",
    ),
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def project_path_key(path: str | Path) -> Path:
    """Return one canonical key for paths stored in manifests or sample objects.

    Candidate training writes project-relative paths while the v04 orchestration
    helpers inspect the fixed private directories through absolute paths.  Using
    a single resolved key prevents a valid sample from looking missing solely
    because those two representations differ.
    """
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = ROOT / candidate
    return candidate.resolve()


def sample_path_index(samples: Iterable[object]) -> dict[Path, object]:
    return {
        project_path_key(Path(str(getattr(sample, "path")))): sample
        for sample in samples
    }


def manifest_samples(
    index: dict[Path, object],
    paths: Iterable[str | Path],
    role: str,
) -> list[object]:
    keys = [project_path_key(path) for path in paths]
    missing = [key for key in keys if key not in index]
    if missing:
        raise RuntimeError(f"{role} Sample 누락: {missing[0]}")
    return [index[key] for key in keys]


def load_external_lock() -> dict[str, object]:
    payload = json.loads(EXTERNAL_LOCK_PATH.read_text(encoding="utf-8"))
    if payload.get("training_allowed") is not False:
        raise RuntimeError("외부 Test Lock의 training_allowed는 false여야 합니다.")
    return payload


def verify_external_lock() -> dict[str, object]:
    payload = load_external_lock()
    for key in ("archive", "combined_manifest", "initial_checkpoint"):
        record = payload[key]
        path = ROOT / str(record["path"])
        if not path.is_file():
            raise FileNotFoundError(f"외부 Test Lock 파일 누락: {path}")
        measured = sha256_file(path)
        if measured != record["sha256"]:
            raise RuntimeError(
                f"외부 Test Lock SHA 불일치: {path}; "
                f"측정={measured}, 잠금={record['sha256']}"
            )
    manifest_record = payload["combined_manifest"]
    manifest = json.loads(
        (ROOT / str(manifest_record["path"])).read_text(encoding="utf-8")
    )
    if manifest.get("dataset_content_sha256") != manifest_record[
        "dataset_content_sha256"
    ]:
        raise RuntimeError("외부 Test Dataset content SHA가 Lock과 다릅니다.")
    if int(manifest.get("sample_count", -1)) != int(payload["sample_count"]):
        raise RuntimeError("외부 Test Sample 수가 Lock과 다릅니다.")
    return payload


def assert_external_sessions_absent(samples: Iterable[object]) -> None:
    sample_list = list(samples)
    lock = load_external_lock()
    locked = set(lock["sequence_ids"])
    leaked = sorted(
        {
            str(getattr(sample, "capture_session_id", ""))
            for sample in sample_list
            if str(getattr(sample, "capture_session_id", "")) in locked
        }
    )
    if leaked:
        raise RuntimeError(
            "V04 외부 Test Session을 Train/Validation/Calibration에 사용할 수 "
            f"없습니다: {', '.join(leaked)}"
        )
    combined_manifest = json.loads(
        (ROOT / str(lock["combined_manifest"]["path"])).read_text(
            encoding="utf-8"
        )
    )
    locked_hashes = {
        str(record["sha256"])
        for record in combined_manifest.get("files", [])
    }
    copied = []
    for sample in sample_list:
        raw_path = getattr(sample, "path", None)
        if raw_path is None:
            continue
        path = project_path_key(Path(str(raw_path)))
        if path.is_file() and sha256_file(path) in locked_hashes:
            copied.append(path)
    if copied:
        raise RuntimeError(
            "V04 외부 Test NPZ와 SHA가 같은 복사본을 Train/Validation/"
            f"Calibration에 사용할 수 없습니다: {copied[0]}"
        )


def validation_session(session: CaptureSessionSpec) -> bool:
    return session.split == "validation"
