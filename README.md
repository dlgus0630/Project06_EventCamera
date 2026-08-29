# Project06_EventCamera

Event Camera 입력에서 움직이는 표적의 8×8 Heatmap Cell을 추론하는 Tiny CNN과
NPU 통합용 INT8 전달 패키지입니다. 이 저장소는 B 담당 영역인 Dataset 검사,
CNN 학습, 대칭 INT8 양자화, Integer Golden 생성 및 전달물 검증 코드를 포함합니다.

## 최종 v03 결과

| 항목 | FP32 | INT8 |
| --- | ---: | ---: |
| Held-out Test Cell Accuracy (256 samples) | 98.44% | 97.66% |
| Held-out Test Mean MAE | 0.219 px | 0.359 px |

- 모델 구조: `64×64×2 → Conv(8) → Conv(16) → Conv(32) → Conv(1) → 8×8×1`
- Weight Layout: OIHW, bias 없음
- Requantization: symmetric INT8, zero-point 0, Q24, ties-away-from-zero
- Argmax: YX Raster Scan, FIRST_MAX
- Version Lock: `model_v03 / weight_v03 / golden_v03 / testvec_v03`
- 최종 전달 ZIP: `results/b_deliver_v03.zip`
- ZIP SHA-256: `2a73ff6a810cd8b44b599440ee85cefbd9e6028dc528a9f364f4af9887c75b90`
- A RTL 회귀: case 3개 × TB 6종 = **18/18 PASS** (2026-08-26 회신)
- A 요청 무표적 보충 ZIP(별도 비공개 전달): `results/b_to_a_no_target_v03_001.zip`
- 보충 ZIP SHA-256: `070e9029088772817b4a63d5a7a39a3d0aa66daa7a6f01750bf6e9b2d77b6523`

## v04 시간축 게이트 지원 전달

A의 v04 요청은 재학습이 아니므로 model_v03 Version Lock을 그대로 유지한다.
PS의 N프레임 연속·위치 반경 R 게이트 튜닝을 위해 무표적 motion 3개와 표적 3개,
각 90프레임의 연속 시퀀스를 추가로 촬영했다.

- 전체 연속 NPZ: 540개
- frame_sequence_index: 각 Session 1..90, step 1
- Event Window: 인접 두 프레임 차분 1회, nominal 33.333 ms @ 30 FPS
- 통합 Manifest: results/temporal_sequences_v03_manifest.json
- A 요청 형식 분리 Manifest: results/no_target_seq_v03_manifest.json,
  results/target_seq_v03_manifest.json
- 비공개 전달 ZIP: results/b_to_a_temporal_sequences_v03_001.zip
- ZIP SHA-256: 27623a2641b7746c9da8cabc1241a7af30f8c28c32b3d056c38ac5bf92a00cf1
- A 회신: handoff/B_TO_A_V04_RESPONSE_001.md

원본 시퀀스와 ZIP은 공개 Git에서 제외하며, Manifest·수집/검증 코드·회신 문서만
버전 관리한다. 이 시퀀스는 시간축 게이트 평가 전용이며 재학습에 사용하지 않는다.

## model_v04 재학습 진행 결과 (A v05 라운드)

A는 기존 외부 연속 Test 540개를 전수 검증한 뒤 시간축 Gate만으로 목표를 만족하지 못해
새 `model_v04 / weight_v04 / golden_v04 / testvec_v04` 재학습을 요청했다. 외부 540개는
SHA Lock과 Session ID 차단으로 학습·Calibration·후보 선택에서 제외한다.

- 촬영 실행기: `ai/collect_v04_session.py`
- 촬영·평가 전체 절차: `ai/V05_MODEL_V04_RETRAIN_RUNBOOK.md`
- Dataset 검증·Manifest: `ai/verify_v04_dataset.py`
- 후보 A/B/C 및 추가 D/E/F: `ai/run_v04_candidates.py`
- 연속 Validation Gate 선택: `ai/select_v04_temporal_gate.py`
- 외부 Test 최종 1회 평가: `ai/eval_temporal_external_v04.py`

새 Dataset은 target Train/Validation `1024/256`, no-target Train/Validation
`960/270`이며 Session 누수·외부 Test 사용·Laser Label은 모두 0건이다. A/B/C와
추가 D/E/F를 Test-blind로 비교했고, INT8 Validation 추천은 candidate E와
Train target+motion-negative Calibration 조합이었다.

연속 Validation 540프레임 결과는 AUC `0.7163`, TPR `95.56%`, FPR `64.81%`,
표적 Cell Accuracy `26.67%`, 위치 오차 median/p95 `8/32 px`로 Gate 기준에
미달했다. 따라서 외부 Test 540개는 열지 않았고 v04를 FINAL로 승격하지 않았다.
현재 정본은 계속 v03이며 자세한 수치와 다음 조치는
`handoff/B_TO_A_V05_INTERIM_FAILURE_001.md`에 기록한다.

## V06 A/C 보존형 재설계 상태

V06은 색상이 없는 Event Tensor 하나에 파란 표적 존재 판정까지 맡기지 않는다.

```text
PS Color Presence Gate  -> 파란 Target Marker 존재 확인
INT8 TinyCNN/NPU        -> color_present=1일 때 8x8 위치 추론
Combined Reference      -> color_present && npu_score > normal_score_th
```

기존 A NPU RTL, C RTL, Register Map, `64x64x2` Tensor, 4-Layer/5,936 Weight,
OIHW/Q24/Golden 형식은 바꾸지 않는다. V06 원본 보존 Train/Validation과 R0~R3를
평가한 결과 Color Presence는 통과했지만 R1 RTL-INT8 위치 정확도 `63.61%`, p95
`48 px`로 실패했다. fixed/slow-medium/simple 부분집합도 `60.93%`, p95 `48 px`라
필수 1회 진단의 분기는 `NEED-STRUCTURE-CR`이다. 외부 Test 540개는 계속 잠겨 있다.

- 재촬영 절차: `ai/V06_REDESIGN_RUNBOOK.md`
- 원본 보존 수집: `ai/collect_v06_session.py`
- Offline Builder: `ai/build_v06_dataset.py`
- 공통 Color Gate: `ai/color_presence_gate.py`
- Color Validation: `ai/eval_v06_color_gate.py`
- R0/R1/R2/R3 실행: `ai/run_v06_candidates.py`
- QAT Calibration 비교: `ai/prepare_v06_qat_scales.py`
- FP32/RTL-INT8 Combined Validation: `ai/eval_v06_combined.py`
- 1회 위치 진단: `ai/diagnose_v06_localization.py`
- 위치 진단 회신: `handoff/B_TO_A_V06_LOCALIZATION_DIAGNOSTIC_001.md`
- 별도 시연 촬영: `ai/DEMO_BLUE_01_CAPTURE_GUIDE.md` (`DEMO_ONLY`)

## 저장소 구성

```text
ai/             Dataset 수집·검사, 학습, INT8 평가, 패키징 및 검증 코드
handoff/        B → A 전달 문서와 최종 모델 Handoff
results/        최종 v03 성능·분할·보정 결과와 전달 ZIP
weights/        최종 FP32 checkpoint와 INT8 OIHW/Q24 산출물
test_vectors/   case00~02 Conv1~4 Integer Golden 벡터
```

촬영 원본 Dataset 디렉터리, Audit 이미지, 가상환경과 중간 학습 후보는 크기 및 개인정보
가능성 때문에 Git에서 제외합니다. A가 독립 score 재현을 위해 요청한 무표적 NPZ
450개도 공개 Git에는 넣지 않고 로컬 보충 ZIP으로 A에게 별도 전달합니다. Git에는
패키징·검증 코드, 파일별 SHA-256 Manifest와 회신 문서만 포함합니다. 자세한 전달 조건은
`handoff/B_TO_A_V03_RESPONSE_001.md`를 참조합니다.

## 환경 준비

Python 3.12 환경을 권장합니다.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## 자체 검증

```bash
PYTHONPATH=ai ./.venv/bin/python ai/train.py --mode self-test
PYTHONPATH=ai ./.venv/bin/python ai/test_v04_retrain_pipeline.py
PYTHONPATH=ai ./.venv/bin/python ai/test_v06_pipeline.py
PYTHONPATH=ai ./.venv/bin/python ai/verify_v04_dataset.py --mode preflight
```

최종 v04 전달물이 생성된 뒤에는 `ai/verify_b_delivery.py`가 Version Lock·Manifest
checksum·ZIP sidecar·OIHW INT8 Weight·Q24 Multiplier와 case00~02의 Conv1~4 출력을
bit-exact로 검증합니다.

## 알려진 제한

97.66%는 품질 Gate를 통과한 **표적 있음 Test**의 위치 Cell 정확도입니다. 현재 CNN
입력은 색상 영상이 아니라 positive/negative grayscale event이므로, max score만으로
손·배경 움직임과 파란 표적을 안정적으로 분리하지 못합니다. Held-out Validation의
무표적 판별 AUC는 0.2972이며, 자세한 조건은 `handoff/B_MODEL_HANDOFF.md`를 참조합니다.
model_v04 후보는 새 Hard Negative 학습으로 연속 Validation TPR을 95% 이상으로
올렸지만 FPR과 위치 일반화 기준을 충족하지 못했다. V06은 exact Argmax를 저장 Gate에서
제거하고 진단 d 분포로만 남기며, 원본 Color Presence와 Event 위치 추론을 분리한다.
현재는 대표 원본 Session이 없으므로 성능 PASS를 주장하지 않는다.
