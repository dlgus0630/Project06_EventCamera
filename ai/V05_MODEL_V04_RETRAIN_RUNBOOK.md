# model_v04 재학습 촬영·평가 Runbook

근거 문서는 `A_TO_B_V05_RETRAIN_REQUEST_001`이다. 기존 v03 strict Dataset과
`b_to_a_temporal_sequences_v03_001.zip`은 수정하지 않는다. 특히 기존 연속 540프레임은
외부 Test라 Train, Validation, Quantization Calibration, 후보 선택에 사용할 수 없다.

## 0. 촬영 전 자동 점검

```bash
PYTHONPATH=ai ./.venv/bin/python ai/verify_v04_dataset.py --mode preflight
```

정상 결과는 외부 Test `training_allowed=False`, 540 Sample Lock과 신규 촬영 경로 2개를
표시한다. 카메라는 제조사 기본 자동 노출·화이트밸런스를 유지하고 별도 색 보정을 하지 않는다.
레이저는 끄고 화면에서 완전히 제거한다.

v04 실행기는 실제 촬영 조도에서 어두운 파란 라벨이 끊기지 않도록 Label 검출에만
`HSV V>=80`, 면적 `250~12000 px²`를 사용한다. 원본 영상과 Event Tensor에는 밝기·색
보정을 적용하지 않는다.

## 1. Target Train — 3 Session × 256

파란 라벨이 붙은 흰 물체를 사용한다. 각 명령은 64 Cell당 4개가 채워지면 자동 종료한다.

```bash
PYTHONPATH=ai ./.venv/bin/python ai/collect_v04_session.py v04_target_train_a --device 2
PYTHONPATH=ai ./.venv/bin/python ai/collect_v04_session.py v04_target_train_b --device 2
PYTHONPATH=ai ./.venv/bin/python ai/collect_v04_session.py v04_target_train_c --device 2
PYTHONPATH=ai ./.venv/bin/python ai/collect_v04_session.py v04_target_train_continuous_extra --device 2
```

- A: 수평 이동과 손·흰 물체 방해
- B: 수직·대각 이동과 그림자 방해
- C: 느림·중간·빠름과 여러 방해물
- continuous_extra: 수평·수직·대각을 멈춤 없이 연결하고 속도를 계속 바꾸는 보강 Train

## 2. Hard Negative Train — 6 Session × 120

파란 라벨과 레이저가 모두 없어야 한다. quiet 장면이 아니라 움직임을 계속 유지한다.

```bash
PYTHONPATH=ai ./.venv/bin/python ai/collect_v04_session.py v04_nt_train_hand --device 2
PYTHONPATH=ai ./.venv/bin/python ai/collect_v04_session.py v04_nt_train_white_object --device 2
PYTHONPATH=ai ./.venv/bin/python ai/collect_v04_session.py v04_nt_train_shadow_background --device 2
PYTHONPATH=ai ./.venv/bin/python ai/collect_v04_session.py v04_nt_train_cable_small_object --device 2
PYTHONPATH=ai ./.venv/bin/python ai/collect_v04_session.py v04_nt_train_lighting_reflection --device 2
PYTHONPATH=ai ./.venv/bin/python ai/collect_v04_session.py v04_nt_train_multiple_objects --device 2
PYTHONPATH=ai ./.venv/bin/python ai/collect_v04_session.py v04_nt_train_combined_motion_extra --device 2
```

## 3. Validation 재설치 경계

Train 촬영을 모두 종료한 뒤 카메라 또는 촬영판을 분리·재설치하고 시간대를 바꾼다.
Validation 명령은 이 사실을 확인하는 `--confirm-reinstalled` 없이는 실행되지 않는다.

## 4. Target Validation — 1 Session × 256

```bash
PYTHONPATH=ai ./.venv/bin/python ai/collect_v04_session.py v04_target_validation --device 2 --confirm-reinstalled
```

64 Cell당 4개이며 수평·수직·대각·속도 변화와 방해물을 모두 포함한다.

## 5. Hard Negative Validation — 3 Session × 90

```bash
PYTHONPATH=ai ./.venv/bin/python ai/collect_v04_session.py v04_nt_validation_hand_white --device 2 --confirm-reinstalled
PYTHONPATH=ai ./.venv/bin/python ai/collect_v04_session.py v04_nt_validation_shadow_lighting --device 2 --confirm-reinstalled
PYTHONPATH=ai ./.venv/bin/python ai/collect_v04_session.py v04_nt_validation_multiple_objects --device 2 --confirm-reinstalled
```

## 6. N/R 선택용 연속 Validation — 6 Sequence × 90

A는 `SCORE_TH/N/R`을 새 Validation에서 고정하라고 했다. 위 균형/Hard Negative 저장본은
프레임 간 cooldown이 있어 N프레임 Gate를 측정할 수 없으므로, 외부 Test를 보지 않고
N/R을 고르기 위한 별도 연속 Validation 540프레임을 촬영한다. 이 데이터는 학습 금지다.

```bash
PYTHONPATH=ai ./.venv/bin/python ai/collect_v04_gate_validation.py v04_gate_val_nt_hand_white --device 2 --confirm-reinstalled
PYTHONPATH=ai ./.venv/bin/python ai/collect_v04_gate_validation.py v04_gate_val_nt_shadow_lighting --device 2 --confirm-reinstalled
PYTHONPATH=ai ./.venv/bin/python ai/collect_v04_gate_validation.py v04_gate_val_nt_multiple_objects --device 2 --confirm-reinstalled
PYTHONPATH=ai ./.venv/bin/python ai/collect_v04_gate_validation.py v04_gate_val_tgt_horizontal --device 2 --confirm-reinstalled
PYTHONPATH=ai ./.venv/bin/python ai/collect_v04_gate_validation.py v04_gate_val_tgt_vertical_diagonal --device 2 --confirm-reinstalled
PYTHONPATH=ai ./.venv/bin/python ai/collect_v04_gate_validation.py v04_gate_val_tgt_speed_change --device 2 --confirm-reinstalled
```

Preview에서 준비 후 `S`를 누르면 90프레임을 하나도 건너뛰지 않고 저장한다. 표적 존재
조건이 중간에 바뀌면 전체 시퀀스를 자동 폐기하고 다시 시작한다.

## 7. 촬영 완료 검증

```bash
PYTHONPATH=ai ./.venv/bin/python ai/verify_v04_dataset.py --mode dataset-check
```

통과 조건:

- 새 target Train/Validation = 768/256 이상
- 새 no-target Train/Validation = 720/270 이상
- target 4개 Session 모두 Cell당 4개 이상
- Session 누수 0, 외부 Test 사용 0, Laser Label 0
- 모든 NPZ와 Audit JPEG의 파일별 SHA-256 Manifest 생성

## 8. 촬영 후 자동 파이프라인

```bash
PYTHONPATH=ai ./.venv/bin/python ai/run_v04_candidates.py
PYTHONPATH=ai ./.venv/bin/python ai/compare_v04_candidates.py
PYTHONPATH=ai ./.venv/bin/python ai/compare_v04_int8_calibration.py
PYTHONPATH=ai ./.venv/bin/python ai/select_v04_temporal_gate.py
PYTHONPATH=ai ./.venv/bin/python ai/finalize_v04_candidate.py
PYTHONPATH=ai ./.venv/bin/python ai/calibrate_score_th.py
PYTHONPATH=ai ./.venv/bin/python ai/eval_int8.py
```

여기까지 strict 기준이 모두 통과한 경우에만 외부 Test를 정확히 한 번 실행한다.

```bash
PYTHONPATH=ai ./.venv/bin/python ai/eval_temporal_external_v04.py --confirm-final
```

외부 Test나 Gate 기준이 실패하면 `FINAL` ZIP을 만들지 않는다. 모두 통과했을 때만 실행한다.

외부 Test PASS 후에는 코드와 최종 결과를 먼저 Git commit한다. 패키저는 작업 트리가
깨끗할 때만 실행되며 그 commit hash를 Handoff·Manifest·A 회신에 자동 기록한다.

```bash
PYTHONPATH=ai ./.venv/bin/python ai/package_v04_delivery.py
PYTHONPATH=ai ./.venv/bin/python ai/verify_b_delivery.py
```
