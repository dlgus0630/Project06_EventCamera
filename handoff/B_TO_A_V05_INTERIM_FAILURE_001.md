# B → A 중간 회신 #001 (v05 라운드) — model_v04 Validation Gate 미통과

| 항목 | 내용 |
|---|---|
| 문서 ID | `B_TO_A_V05_INTERIM_FAILURE_001` |
| 기준 요청 | `A_TO_B_V05_RETRAIN_REQUEST_001` |
| 상태 | `INTERIM / NOT FINAL` |
| 현재 정본 | `model_v03 / weight_v03 / golden_v03 / testvec_v03` |
| 외부 Test 540 사용 | `0` |

## 1. Dataset

| 구분 | Train | Validation |
|---|---:|---:|
| 새 target | 1,024 | 256 |
| 새 no-target | 960 | 270 |

- 새 target 총 1,280개, 새 no-target 총 1,230개
- quiet no-target 0개
- Session 누수 0건
- 외부 Test 학습·Calibration·후보 선택 사용 0건
- Laser 기반 Label 0건
- 파일별 SHA-256: `results/model_v04_dataset_manifest.json`

## 2. FP32 Validation 후보 비교

후보 단계에서는 strict Test와 외부 Test를 평가하지 않았다.

| 후보 | Cell Accuracy | Score AUC | FPR@0 | MAE | Best epoch |
|---|---:|---:|---:|---:|---:|
| A | 97.66% | 0.3018 | 94.59% | 0.156 px | 1 |
| B | 73.24% | 0.7877 | 84.86% | 3.492 px | 199 |
| C | 95.90% | 0.3014 | 94.59% | 0.258 px | 1 |
| D | 95.90% | 0.3014 | 94.59% | 0.258 px | 1 |
| E | 80.27% | 0.6518 | 91.89% | 2.297 px | 1 |
| F | 73.44% | 0.7874 | 85.41% | 3.453 px | 2 |

- D: localization weight 8 + D4 증강
- E: B checkpoint에서 위치 회복 2단계 fine-tuning
- F: B가 가장 높은 점수를 준 Train no-target 상위 50%를 3회 반복한 Hard Negative Mining

## 3. INT8 Validation 선택

Validation 우선순위에 따른 추천은 candidate E, `target_plus_motion_negative`
Calibration, `SCORE_TH=1`이다.

| 항목 | 결과 |
|---|---:|
| INT8 Cell Accuracy | 63.09% |
| Score AUC | 0.6087 |
| TPR / FPR | 96.09% / 77.57% |
| FP32→INT8 Accuracy 하락 | 17.19 pp |
| FP32/INT8 Cell Agreement | 74.02% |
| 위치 오차 median / p95 | 0 / 32 px |

## 4. 연속 Validation 540프레임

| 항목 | 결과 | 요구 기준 | 판정 |
|---|---:|---:|---|
| Score AUC | 0.7163 | >=0.95 | FAIL |
| TPR | 95.56% (258/270) | >=95% | PASS |
| FPR | 64.81% (175/270) | <=1% | FAIL |
| Target Cell Accuracy | 26.67% (72/270) | >=90% | FAIL |
| 위치 median / p95 | 8 / 32 px | <=4 / <=8 px | FAIL |
| 통과 SCORE_TH/N/R 후보 | 0/110 | 1 이상 | FAIL |

외부 Test 540개는 실행하지 않았다. strict Test도 최종 후보 확정 전이므로 실행하지 않았다.

## 5. 원인과 다음 조치 요청

추가 target 촬영에서 총 17,616 Frame 중 Argmax를 제외한 정렬 품질 Gate 통과는
1,350 Frame이었지만 `Positive Energy Argmax == Label Cell`까지 통과한 Frame은
491개였다. 빠른 움직임에서 현재 파란 마커 Cell과 가장 강한 Event Cell이 달라지는
Frame이 학습에서 제외되어 연속 시퀀스 위치 일반화가 개선되지 않았다.

동일 strict Gate로 촬영량만 늘리는 실험과 Train-only Hard Negative Mining은
Validation FPR을 해결하지 못했다. 다음 라운드 전에 아래 중 하나의 승인이 필요하다.

1. 추가 Training-only 연속 target Frame에 한해 Positive Argmax 조건을 완화하고,
   최소 target event pixel/ratio와 `TARGET_MARKER` 중심 Label은 유지한다.
2. 위 완화를 허용하지 않으면 Event Window 또는 동결 CNN 구조 변경 절차를 시작한다.

승인 전까지 v04는 `FINAL`로 전달하지 않으며 v03 정본을 유지한다.
