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
python ai/train.py --mode self-test
python ai/verify_b_delivery.py --root . --archive results/b_deliver_v03.zip
```

정상 전달물은 Version Lock·Manifest checksum·OIHW INT8 Weight·Q24 Multiplier와
case00~02의 Conv1~4 출력을 bit-exact로 통과합니다.

## 알려진 제한

97.66%는 품질 Gate를 통과한 **표적 있음 Test**의 위치 Cell 정확도입니다. 현재 CNN
입력은 색상 영상이 아니라 positive/negative grayscale event이므로, max score만으로
손·배경 움직임과 파란 표적을 안정적으로 분리하지 못합니다. Held-out Validation의
무표적 판별 AUC는 0.2972이며, 자세한 조건은 `handoff/B_MODEL_HANDOFF.md`를 참조합니다.
