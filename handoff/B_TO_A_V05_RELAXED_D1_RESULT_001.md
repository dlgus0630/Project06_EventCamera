# B → A V05 Relaxed-d1 결과 #001

| 항목 | 내용 |
|---|---|
| 문서 ID | `B_TO_A_V05_RELAXED_D1_RESULT_001` |
| 작성일 | 2026-08-28 |
| 정정일 | 2026-08-28 — 연속 MAE·Gate 분모·사전 탐색 사용 이력 정정 |
| 발신 | B — CNN 학습 / 양자화 / Golden |
| 수신 | A — NPU RTL / SoC / 최종 통합 |
| 근거 문서 | `A_TO_B_V05_TRAINING_GATE_APPROVAL_001` |
| 판정 | **[PASS 후보 없음]** — 외부 Test 실행 금지 유지 |
| 정본 | `model_v03 / weight_v03 / golden_v03 / testvec_v03` 유지 |

## 0. 계약 준수 상태

```text
Validation/Test Gate 완화        0건
외부 Test 540개 실행             0건
외부 Test 540개 학습/보정 사용    0건
d>=2 학습 사용                   공식 V05 비교 0건 / 폐기한 사전 탐색 313건
relaxed 표본 <= strict 표본      256 <= 2176  (§4 상한 준수)
최소 Target Event pixel/ratio    유지 (§3 조건 3)
Label 출처                       TARGET_MARKER 100%, 레이저 Label 0건
```

Train에만 적용한 거리 완화는 `--max-train-positive-argmax-distance`로 분리했고
Validation/Test는 항상 `d=0`이다.

## 1. 앞선 초안이 무효였음을 먼저 보고한다

동일 문서 ID의 이전 초안은 **폐기**한다. 사유는 다음과 같다.

strict / relaxed 두 실험 모두 `best_epoch=1`로 종료되어, 실제로는 학습된 모델이
아니라 **동일한 초기 checkpoint 두 벌을 비교**한 상태였다. 원인은 선택 지표다.

```text
selection_score = cell_accuracy + selection_auc_weight * score_auc
```

초기 checkpoint(`candidate_b`)의 cell_accuracy가 이미 0.78 수준이라 epoch 1이
selection_score를 선점하고, `localization_weight 8 : score_weight 0.5`(16:1) 설정에서
학습이 진행되면 위치는 오르는 대신 AUC가 떨어져 epoch 1을 넘지 못한 채 patience로
조기 종료됐다.

`score_weight`를 4.0(2:1)으로 올려 score head 붕괴를 막고, 두 조건을 모두 300 epoch
완주시켜 재실행했다. 두 실행 모두 `best_epoch=287`로 정상 학습됐다.

또한 이전 relaxed-d1 촬영분은 속도 분포가 `slow 226 / medium 28 / fast 2`로 편중되어
§5 보고 항목 3(속도별 지표)을 채울 수 없었다. 재촬영으로 교체했다.

## 2. Dataset

| 구분 | 장수 | 세션 | 비고 |
|---|---:|---:|---|
| v03 strict target | 1664 | 5 | 기존 |
| v04 strict target | 1280 | 5 | 기존 |
| v04 relaxed-d1 target | 256 | 1 | **재촬영** |
| no-target (v03+v04) | 1680 | 15 | 기존 |

Train/Validation 구성 (`--split-strategy session`, Validation은 두 실험 동일한 512개):

| 실험 | target Train | target Validation | no-target Train | no-target Validation |
|---|---:|---:|---:|---:|
| strict `d=0` | 2176 | 512 | 1210 | 370 |
| strict + relaxed `d=1` | 2432 | 512 | 1210 | 370 |

Validation 512개는 두 실험이 **완전히 동일**함을 파일 단위로 확인했다(교집합 512,
차집합 0). 품질 Gate 탈락 0건.

### 재촬영한 relaxed-d1 속도 분포

| | 이전 초안 | **본 보고** |
|---|---:|---:|
| slow | 226 | 55 |
| medium | 28 | **154** |
| fast | 2 | **47** |

64 Cell × 4개, `min-per-cell=4` 충족.

## 3. 거리별 Frame 수 (§5 항목 2)

신규 연속 Validation 표적 시퀀스 267 Frame을 `d = max(|argmax_x - label_x|,
|argmax_y - label_y|)`로 집계했다. 각 90 Frame 시퀀스의 첫 Frame은 같은 시퀀스 안의
previous Frame이 없으므로 1개씩 제외했다(`270 - 3 = 267`). 이 데이터는 외부 Test
540개가 아니다.

| d | Frame | 비율 | 누적 |
|---:|---:|---:|---:|
| 0 | 29 | 10.9% | 10.9% |
| 1 | 58 | 21.7% | 32.6% |
| 2 | 95 | 35.6% | 68.2% |
| 3 | 66 | 24.7% | 92.9% |
| >=4 | 19 | 7.1% | 100% |

속도별:

| 속도 | n | d=0 | d=1 | d>=2 | d<=1 누적 |
|---|---:|---:|---:|---:|---:|
| slow | 87 | 12 | 23 | 52 | 40.2% |
| medium | 169 | 17 | 33 | 119 | 29.6% |
| fast | 11 | **0** | 2 | 9 | 18.2% |

**빠른 움직임에서 `d=0`은 0건이다.** exact Argmax 조건이 빠른 Frame을 통째로
제외한다는 A의 §1 관찰은 수치로 확인된다.

## 4. Validation 결과 (§5 항목 3·4)

두 실험 모두 seed 42, 동일 초기 checkpoint, 동일 loss·learning rate·D4 증강,
300 epoch 완주, `best_epoch=287`.

### 4-1. 전체 Validation (저장 Sample 512개)

| 지표 | strict `d=0` | strict + `d<=1` | 변화 |
|---|---:|---:|---:|
| Cell Accuracy | **0.7871** | 0.7773 | −0.98pp |
| Target Mean MAE | **2.438 px** | 2.562 px | +0.124 px |
| Score AUC | **0.7953** | 0.7584 | −3.69pp |
| Score Margin | **+1.862** | +1.517 | −0.345 |
| TPR @ SCORE_TH=0 | 0.9883 | **0.9980** | +0.97pp |
| **FPR @ SCORE_TH=0** | **0.8892** | 0.9324 | **+4.32pp (악화)** |

### 4-2. 속도별 — 연속 Validation 267 Frame

저장 Sample 기준 속도 분해는 fast 표본이 1개뿐이라 사용할 수 없어, 프레임이 끊기지
않는 연속 Validation 시퀀스에서 인접 Frame 이동량으로 속도를 계산했다.
(slow `<=1`, medium `1~4`, fast `>4`, 64×64 좌표계 px/frame)

| 속도 | n | strict Cell Acc | relaxed Cell Acc | strict MAE | relaxed MAE |
|---|---:|---:|---:|---:|---:|
| slow | 87 | 0.4138 | **0.4368** | 5.379 px | **4.874 px** |
| medium | 169 | 0.1953 | **0.2308** | 11.503 px | **8.710 px** |
| fast | 11 | 0.0000 | 0.0000 | 17.091 px | **9.818 px** |
| **전체** | 267 | 0.2584 | **0.2884** | 9.738 px | **7.506 px** |

MAE는 64x64 좌표계에서 예측 Cell 중심과 `target_xy`의 축별 절대오차 평균이다. 앞선
초안의 `89.43~203.64 px` 값은 0~60 범위의 Cell 중심 좌표에서 나올 수 없는 계산 오류라
폐기했다. §4-1과 표본 구성이 다르므로 두 MAE를 직접 비교하지 않는다.

## 5. 판정 (§5 항목 5·8)

**relaxed-d1은 채택하지 않는다.**

- Validation 권고: `strict_baseline`
- 사유: **FPR이 0.8892 → 0.9324로 악화**되었다. A §5는 FPR이 악화된 후보를
  통과시키지 않는다. Score AUC와 Margin도 함께 하락했다.

다만 결론이 이전 초안과 같더라도 내용은 다르므로 아래를 함께 기록한다.

**relaxed-d1은 위치 성능 자체는 개선한다.** 연속 Validation 전체 Cell Accuracy가
0.2584 → 0.2884(+3.0pp), MAE가 9.738 → 7.506 px(−22.9%)로 slow·medium·전체에서
일관되게 개선됐다. 즉 "효과 없음"이 아니라 **"위치는 개선되나 FPR을 대가로 지불"**
이 정확한 서술이다.

### fast 구간에 대한 유보

fast는 두 모델 모두 `0/11`이다. 별도 실행(위치 지표만으로 선택, Score AUC가 0.5
미만으로 붕괴한 모델)에서는 relaxed가 fast 0.2727 대 strict 0.0909로 3배 높았으나,
score head가 정상인 공정 비교에서는 차이가 없었다.

**fast 표본이 11개뿐이라 어느 방향으로도 결론을 내릴 수 없다.** §5 항목 3을 신뢰
가능한 수준으로 채우려면 연속 Gate Validation을 fast 위주로 추가 촬영해야 한다.
학습 데이터는 fast 47장을 확보했으나 평가 데이터가 11장이다.

## 6. 미실행 항목

§5 항목 6·7(INT8 Cell Accuracy, FP32/INT8 Agreement, 양자화 하락, Calibration 구성과
SCORE_TH)은 실행하지 않았다. FP32 단계에서 통과 후보가 없어 INT8로 진행할 대상이
없기 때문이다. §7의 순서(FP32 후보 선정 → INT8 → SCORE_TH/N/R → 외부 Test)를 지킨다.

## 7. A에게 요청 — Target Event ratio 완화 검토

거리 완화만으로는 빠른 움직임 Frame이 학습에 들어올 수 없음을 실측했다. 실제 병목은
`--min-target-event-ratio 0.10`이다.

연속 Validation 267 Frame에 현행 Gate를 적용한 조건별 통과 수:

| 조건 | fast 통과 | 전체 통과 |
|---|---:|---:|
| ratio `0.10` + `d=0` (현행) | **0/11** | 7/267 |
| ratio `0.03` + `d=0` | **0/11** | 29/267 |
| ratio `0.10` + `d<=3` | **0/11** | 12/267 |
| ratio `0.03` + `d<=3` | **10/11** | **183/267** |

조건별 탈락률(전체 267 Frame 기준):

| 조건 | 탈락 |
|---|---:|
| ratio `>= 0.10` | **248 (92.9%)** |
| Positive Argmax 일치 | 238 (89.1%) |
| Target Positive `>= 4` | 52 (19.5%) |
| Target Event `>= 8` | 10 (3.7%) |
| active `8~1200` | 1 (0.4%) |

위 탈락 수와 앞선 통과 수는 모두 같은 267 Frame 분모다. 시퀀스별 첫 Frame 3개를
포함해 270으로 계산했던 이전 탈락 표는 분모 불일치로 폐기했다.

실측 ratio 중앙값은 속도에 반비례한다.

```text
slow   0.063
medium 0.047
fast   0.036
```

속도가 오르면 화면 전체 Event는 늘지만(active 중앙값 256 → 693 → 944) 표적 Cell의
Event는 그만큼 늘지 않아 표적의 몫이 줄어드는 물리적 특성이다. 따라서 §3 조건 3을
그대로 유지하는 한, 어떤 거리 정책을 쓰더라도 fast Frame은 Train에 포함될 수 없다.

**요청 사항**

1. Training-only에 한해 `min_target_event_ratio`를 `0.10` → `0.03`으로 완화
2. 1과 함께 거리 `d<=3` 허용 (둘 중 하나만으로는 fast 통과가 0/11로 동일)
3. Validation/Test의 ratio·거리 조건은 **현행 유지**

두 조건을 함께 적용해야 fast 통과가 `0/11 → 10/11`이 된다. 하나만 완화하면 효과가
없음을 위 표에서 확인했다.

## 8. 사전 준비 상태

A 승인 시 즉시 진행할 수 있도록 사전 실험용 데이터를 촬영해 두었다.

```text
경로   ai/dataset_samples_target_v04_preapproval_relaxed_private
세션   v04_target_train_preapproval_relaxed
장수   512  (64 Cell x 8)
조건   ratio >= 0.03, 0 <= d <= 3
분포   d0 82 / d1 117 / d2 200 / d3 113
       ratio 중앙값 0.055, 이 중 381장(74%)은 현행 ratio 0.10이면 저장 불가
```

이 데이터는 **공식 V05 strict/relaxed 비교, 납품 후보 선정, 정본 승격,
Validation/Test에는 사용하지 않았다.** 다만 A 승인 전 파이프라인 확인용 탐색 실행
`relaxed_ratio03_d3`에서 Train 2,944장 중 이 세션 512장을 사용했고, 그중 d>=2는
313장이다. 해당 실행은 `best_epoch=1`의 폐기된 smoke run이며 공식 결과로 사용하지
않았지만, "학습 사용 0건"이라는 이전 표현은 사실과 달라 정정한다.

## 9. 다음 단계 제안

```text
[A가 §7을 승인하는 경우]
  -> ratio 0.03 + d<=3 조건으로 strict / relaxed 재비교
  -> FPR 비악화 확인 후 INT8 -> SCORE_TH/N/R -> 외부 Test

[A가 §7을 승인하지 않는 경우]
  -> 현행 Gate로는 fast Frame 학습이 구조적으로 불가능함을 근거로
     Event Window 또는 CNN 구조 CR 검토를 요청한다
```

어느 경우든 연속 Gate Validation의 fast 표본 확충(현재 11 Frame)이 선행되어야
§5 항목 3을 신뢰 가능한 수준으로 보고할 수 있다.

## 10. 최종 확인

```text
외부 Test 540개       실행 0건 / 학습 0건 / 보정 0건 / 후보 선택 0건
정본                  model_v03 유지
FP32 통과 후보        없음
INT8 진행             없음
d>=2 학습 사용        공식 V05 비교 0건 / 폐기한 사전 탐색 313건
```
