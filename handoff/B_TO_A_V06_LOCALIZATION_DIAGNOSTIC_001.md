# B → A V06 위치 실패 1회 진단 회신 #001

| 항목 | 내용 |
|---|---|
| 문서 ID | `B_TO_A_V06_LOCALIZATION_DIAGNOSTIC_001` |
| 상위 지침 | `A_TO_B_V06_LOCALIZATION_DIAGNOSTIC_001` |
| 작성일 | 2026-08-29 |
| 상태 | **INTERIM · FINAL 승인 아님** |
| 기준 모델 | `R1 / weights/v06_candidates/r1_v03_exact.pt` |
| 최종 분기 | **`NEED-STRUCTURE-CR`** |

## 1. 실행 Lock

- §4의 필수 진단은 고정 Dataset/Split에서 **1회** 수행했다.
- 평가·Calibration·Threshold 진단에 외부 Test 540개를 사용하지 않았다: `0건`.
- R4 이상 후보, 추가 일반 재학습, 일반 재촬영을 수행하지 않았다.
- A/C RTL, Register Map, `64x64x2` Tensor와 5,936 parameter CNN을 변경하지 않았다.
- R1 INT8을 위치 기준으로 사용했다. FP32와 기존 strict 회귀는 별도 표로 분리했다.

재현 명령:

```bash
PYTHONPATH=ai ./.venv/bin/python ai/diagnose_v06_localization.py
```

## 2. Dataset·Split·누수 확인

평가 대상은 `ai/v06_selected_sessions.json`이 선택한
`ai/v06_dataset_private`의 연속 Validation이다.

| 항목 | 실제 값 |
|---|---:|
| Train / Validation Session | `9 / 8` |
| Train Target raw / pair / eligible | `1,650 / 1,644 / 1,609` |
| Train No-target raw / pair / eligible | `900 / 897 / 897` |
| Validation Target raw / pair / eligible | `1,350 / 1,345 / 1,308` |
| Validation No-target raw / pair / eligible | `900 / 897 / 897` |
| External Test 540 사용 | **`0`** |
| 원본 Color 보존 | `17/17 Session PASS` |
| Previous/Current index 보존 | `2,242/2,242 Validation pair PASS` |

Target eligible 조건 분포:

| Split | Camera fixed / moving | slow / medium / fast |
|---|---:|---:|
| Train | `1,018 / 591` | `1,117 / 451 / 41` |
| Validation | `731 / 577` | `900 / 389 / 19` |

고정값 SHA-256:

```text
Session selection : 5fa054be155d94912f22ed74491412e77381f8cf9f999cd9b0a7f727dd6f64ea
R1 split manifest : 2c442583a4d2775f441222ecccbfe8792f622ac71a66505a7137e2bf8e9bd925
Dataset aggregate : ccd8f795ddf0ec448e288cd2d86c5ec18ce41cc8d992bfcc1c995a68139effb4
R1 checkpoint     : 5ef4866b119474da4693da18a6a745a771a84ee706bf67563b470e2a6d63c598
```

Session별 Manifest SHA는
`results/v06_localization_diagnostic/dataset_inventory.json`에 전부 기록했다.

## 3. R1 INT8 전체 오차 Histogram

`d_cell=max(|pred_x-label_x|,|pred_y-label_y|)`, `pixel_error=8*d_cell`로
eligible Target `1,308` Frame을 전수 집계했다.

| d_cell | pixel error | Frame |
|---:|---:|---:|
| 0 | 0 px | 832 |
| 1 | 8 px | 176 |
| 2 | 16 px | 73 |
| 3 | 24 px | 93 |
| 4 | 32 px | 37 |
| 5 | 40 px | 30 |
| 6 | 48 px | 52 |
| 7 | 56 px | 15 |

```text
INT8 Cell Accuracy = 832 / 1308 = 63.61%
median              = 0 px
p95                 = 48 px
```

## 4. Current 대 Previous Label

Previous Color label이 검출된 `1,308` Frame 전부를 비교했다.

| 분류 | R1 INT8 Frame |
|---|---:|
| Current만 일치 | 124 |
| Previous만 일치 | 49 |
| 둘 다 일치 | 708 |
| 둘 다 불일치 | 427 |

| 경로 | Current Accuracy | Previous Accuracy | 판정 |
|---|---:|---:|---|
| R1 INT8 | **63.61%** | 57.87% | Current 우세 |
| R1 FP32 | **64.83%** | 58.26% | Current 우세 |

Channel별 단순 Event-energy Argmax는 Positive가 Current/Previous
`30.05% / 41.59%`, Negative가 `40.52% / 29.82%`였다. 두 Channel의 강조 시점은
다르지만 학습 모델의 최종 예측은 Current가 더 높다. 따라서
`ROOT-CAUSE-TIMEALIGN` 분기는 아니다.

## 5. 조건별 R1 INT8 위치 성능

| 조건 | Frame | Cell Acc | median | p95 |
|---|---:|---:|---:|---:|
| Camera fixed | 731 | 61.56% | 0 px | 48 px |
| Camera moving | 577 | 66.20% | 0 px | 40 px |
| slow | 900 | 63.67% | 0 px | 48 px |
| medium | 389 | 64.01% | 0 px | 32 px |
| fast | 19 | 52.63% | 0 px | 33.6 px |
| 방해물 없음 | 720 | 64.72% | 0 px | 48 px |
| 방해물 있음 | 588 | 62.24% | 0 px | 32 px |
| 화면 중앙 | 774 | 64.21% | 0 px | 32 px |
| 화면 가장자리 | 534 | 62.73% | 0 px | 48 px |
| **fixed + slow/medium + 방해물 없음** | **430** | **60.93%** | **0 px** | **48 px** |

Camera moving, fast, 방해물, 가장자리 중 하나에서만 붕괴하는 형태가 아니다. 가장
단순한 `fixed + slow/medium + 방해물 없음`도 `<90%`, p95 `>8 px`이므로 §5의
마지막 분기에 정확히 해당한다.

Cell별 전체 결과는 `per_condition_metrics.json`의 64개 Cell 표에 있다. 기존 Train
수량과 Cell Accuracy 상관도 `r=+0.102`였으므로 특정 Cell 수량 부족 하나로 분기하지 않는다.

Top-1/Top-2 margin 중앙값은 전체 `6`, 정답 `9`, 오답 `3`이다. 오답에서 낮아지는
경향은 있으나, 오답 `476`개 중 margin `<=2`는 `197`개뿐이고 정답도 `123`개가 같은
구간에 있다. fixed/simple 범위 자체가 크게 미달하므로 Hard Positive 후보보다 §5의
구조 CR 분기를 우선한다.

## 6. 실패 Frame 증거

- 전체 오답 `476`개는 `per_frame_predictions.csv`에 모두 남겼다.
- 큰 오차 우선 64개를 `failure_montage/`에 PNG로 만들었다.
- 각 PNG에는 Previous/Current Color, Positive/Negative Tensor, INT8 Heatmap,
  Current GT, Previous GT, Prediction, Top-1/Top-2/마진, Session/Frame/속도/Camera를
  한 화면에 넣었다.

## 7. Raw false Frame과 3회 Lock 분리

Color 원본 Validation `900` Frame에서 raw false frame은 `2`개다.

| Session | Frame | Color area | INT8 pred | score |
|---|---:|---:|---:|---:|
| `v06_nt_n3_val` | 279 | 293 | (7,1) | 16 |
| `v06_nt_n3_val` | 284 | 287 | (7,2) | 24 |

두 Frame은 5 Frame 떨어져 있다. `LOCK_CONFIRM_UPDATES=3`을 연속 Frame에 적용하면
실제 activation sequence는 **`0건`**이다. 그러므로 `2/900` raw Color FPR과
최종 안전 Gate 뒤 sequence activation을 같은 실패로 기록하지 않는다.

## 8. 구현 정합성

| 시험 | 결과 | 근거 |
|---|:---:|---|
| HWC NPZ → CHW INT8 | PASS | 채널별 probe 값·형상 확인 |
| X/Y·8x8 Raster | PASS | 64 Cell 전수, mismatch 0 |
| FIRST_MAX tie | PASS | flat index 5/17 tie에서 5 선택 |
| D4 + Translation Label | PASS | 576 case, mismatch 0 |
| Previous/Current index | PASS | 2,242 pair, mismatch 0 |
| Current Color 중심 Label | PASS | 1,308 Frame, mismatch 0 |
| RTL-aware Fake-Quant ↔ RTL Integer Layer | PASS | 16 Tensor × 4 Layer, first mismatch 없음 |

Validation 진단용 normal `SCORE_TH`는 `8`이다. 선택 규칙은 signed INT8 범위에서
`TPR>=95%`, `FPR<=1%`를 유지하는 가장 높은 값이며, 결과는 TPR `95.54%`, FPR
`0.223%`다. 이 값은 외부 Test/FINAL Lock이 아니라 선택 Dataset을 명시한 진단값이다.

## 9. Strict 회귀 분리

기존 `ai/dataset_samples_target_v03_strict` `1,664`개에서 별도로 측정했다.

| 후보 | FP32 Cell | INT8 Cell | INT8 MAE | Agreement | FP32→INT8 drop |
|---|---:|---:|---:|---:|---:|
| R0 | 68.51% | 66.77% | 5.73 px | 90.99% | 1.74 pp |
| R1 | 73.74% | 70.91% | 5.18 px | 89.60% | 2.82 pp |
| R2 | 64.78% | 63.94% | 6.44 px | 88.52% | 0.84 pp |
| R3 | 74.70% | 72.36% | 4.79 px | 89.78% | 2.34 pp |

전 후보가 §10.2의 INT8 Cell `>=95%`, MAE `<=1 px`, Agreement `>=97%`를
통과하지 못했다. 연속 Validation Agreement와 strict Agreement를 섞지 않았다.

## 10. 결정 분기

```text
Previous가 Current보다 높음                  아니오
Camera moving에서만 붕괴                     아니오
fast에서만 붕괴                              아니오
방해물 있을 때만 붕괴                        아니오
특정 Cell 수집량/좌표 문제                    아니오
fixed/slow-medium/simple도 <90%, p95>8        예
```

따라서 추가 일반 후보 수는 `0`이고 일반 재촬영·재학습은 중단한다. 정식 범용
`model_v04 FINAL`로 패키징하지 않는다. 별도 시연이 필요하면 상위 지침 §6의
`DEMO_BLUE_01`을 **DEMO_ONLY** 범위로 새 Train/Validation Session에 촬영할 수 있지만,
통과 전에는 `DEMO-PROFILE-PASS`로 표기하지 않는다.

구조 CR 요청 범위는 다음과 같다.

1. 8x8 출력 해상도 또는 위치 기준의 정합성 검토
2. Objectness/좌표 회귀 Head 허용 여부
3. Event Window 확장 허용 여부
4. 위 형상을 유지할 경우 Cell `>=90%`, p95 `<=8 px` 기준 재검토

## 11. 산출물

```text
handoff/B_TO_A_V06_LOCALIZATION_DIAGNOSTIC_001.md
results/v06_localization_diagnostic/error_histogram.json
results/v06_localization_diagnostic/per_frame_predictions.csv
results/v06_localization_diagnostic/per_condition_metrics.json
results/v06_localization_diagnostic/previous_vs_current_label.json
results/v06_localization_diagnostic/failure_montage/
results/v06_localization_diagnostic/color_false_frames/
results/v06_localization_diagnostic/manifest.json
```

추가 재현 근거는 `dataset_inventory.json`, `implementation_consistency.json`,
`score_threshold_diagnostic.json`, `decision.json`에 있다. 실행 당시 공개 HEAD는
`f7790439f20d630a9c9adba3a9fdf461090023bf`였고 진단 Manifest의 dirty 상태는 그
실행 시점을 보존한다. V06 코드·R0~R3 결과·필수 진단 근거를 처음 묶은 재현 기준
커밋은 `3f48bc0`이다.

## 12. 최종 한 줄 회신

```text
[x] NEED-STRUCTURE-CR : fixed/slow-medium/simple도 Cell 60.93%, p95 48 px로 미달하여 현 2채널/5,936 parameter 구조의 일반 재학습을 중단하고 A의 구조 변경 승인을 요청한다.
```
