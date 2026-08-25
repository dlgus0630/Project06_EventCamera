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

## 저장소 구성

```text
ai/             Dataset 수집·검사, 학습, INT8 평가, 패키징 및 검증 코드
handoff/        B → A 전달 문서와 최종 모델 Handoff
results/        최종 v03 성능·분할·보정 결과와 전달 ZIP
weights/        최종 FP32 checkpoint와 INT8 OIHW/Q24 산출물
test_vectors/   case00~02 Conv1~4 Integer Golden 벡터
```

촬영 원본 Dataset, Audit 이미지, 가상환경과 중간 학습 후보는 크기 및 개인정보 가능성
때문에 Git에서 제외합니다. 최종 모델과 재현 가능한 평가/전달 산출물은 포함합니다.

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
