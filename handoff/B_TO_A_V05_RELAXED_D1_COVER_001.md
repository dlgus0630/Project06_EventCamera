# B → A V05 relaxed-d1 회신 전달문 #001

| 항목 | 내용 |
|---|---|
| 문서 ID | `B_TO_A_V05_RELAXED_D1_COVER_001` |
| 작성일 | 2026-08-28 |
| 정정일 | 2026-08-28 — 연속 MAE 및 사전 탐색 사용 이력 정정 |
| 본문서 | `handoff/B_TO_A_V05_RELAXED_D1_RESULT_001.md` |
| 근거 문서 | `A_TO_B_V05_TRAINING_GATE_APPROVAL_001` |
| 판정 | **PASS 후보 없음** |

## 0. 먼저 확인

```text
외부 Test 540개    실행 0건 / 학습 0건 / 보정 0건 / 후보 선택 0건
SHA-256 lock       일치 확인 (27623a26...)
정본               model_v03 유지
```

## 1. 이전 초안 무효 정정

동일 문서 ID의 이전 초안을 폐기하고 다시 보고한다.

strict / relaxed 두 실험 모두 `best_epoch=1`로 종료되어, 실제로는 학습된 모델이
아니라 **동일한 초기 checkpoint 두 벌을 비교**한 상태였다. 선택 지표
`cell_accuracy + w * score_auc`에서 초기 checkpoint의 cell_accuracy가 이미 높아
epoch 1이 선점했고, `localization:score = 16:1` 설정에서 학습 중 AUC가 떨어져
이를 넘지 못한 채 patience로 조기 종료됐다.

`score_weight`를 4.0(2:1)으로 올리고 두 조건을 300 epoch 완주시켜 재실행했다.
두 실행 모두 `best_epoch=287`로 정상 학습됐다.

relaxed-d1 촬영분도 속도 분포가 `slow 226 / medium 28 / fast 2`로 편중되어 §5
항목 3을 채울 수 없었으므로 재촬영했다(`slow 55 / medium 154 / fast 47`).

## 2. 판정

**relaxed-d1 채택 불가.** FPR@0이 `0.8892 -> 0.9324`로 악화되어 §5 규칙에 걸린다.

다만 "효과 없음"이 아니다. 연속 Validation 267 Frame에서 위치 성능은 개선됐다.

| 지표 | strict | relaxed-d1 |
|---|---:|---:|
| Cell Accuracy | 0.2584 | **0.2884** |
| MAE | 9.738 px | **7.506 px** |
| FPR@0 (저장 Sample) | **0.8892** | 0.9324 |
| Score AUC | **0.7953** | 0.7584 |

연속 MAE는 64x64 좌표계의 예측 Cell 중심과 `target_xy` 사이 축별 절대오차 평균이다.
이전 `131.76/111.80 px`는 계산 오류로 폐기했다.

**위치는 개선되나 FPR을 대가로 지불**하는 상태다.

## 3. 증명 범위 — 오해가 없도록 명시한다

### 증명된 것

A가 승인한 조건(`ratio >= 0.10` + `d <= 1`)으로는 빠른 움직임이 개선되지 않는다.
근거는 두 가지다.

1. **게이트 수준** — 연속 Validation 267 Frame에 현행 Gate를 적용하면 fast 통과가
   `0/11`이다. 거리를 `d <= 3`까지 풀어도 `ratio >= 0.10`이면 여전히 `0/11`이다.
   즉 fast Frame은 Train에 **존재할 수 없다**.
2. **모델 수준** — 공정 비교(300 epoch, `best_epoch=287`)에서 strict, relaxed
   두 모델 모두 fast Cell Accuracy가 `0/11`이다.

### 증명되지 않은 것

**`ratio` 완화 시 fast가 개선되는지는 아직 모른다.** 사전 촬영분으로 승인 전
파이프라인 smoke run을 한 차례 수행했으나 `best_epoch=1`에서 폐기했으며, 공식 비교나
후보 선정에는 사용하지 않았다. 현재 확인된 것은 `ratio 0.03 + d<=3`이면 fast Frame이
`10/11` 통과한다는 **데이터 확보 가능성**까지이며, 성능 개선을 의미하지 않는다.

또한 fast 표본이 11 Frame뿐이라 모델 쪽 `0/11`은 통계적 근거가 약하다.

### 요약

```text
승인된 레버(거리)로는 fast Frame이 학습에 들어오지도 못한다.
따라서 개선 여부를 시험할 기회 자체가 없었다.
ratio를 완화해야 비로소 시험이 가능해진다.
```

## 4. 요청 1 — Training-only `min_target_event_ratio` `0.10 -> 0.03`

연속 Validation 267 Frame 기준 조건별 통과 수:

| 조건 | fast 통과 | 전체 통과 |
|---|---:|---:|
| `ratio 0.10` + `d=0` (현행) | 0/11 | 7/267 |
| `ratio 0.03` + `d=0` | 0/11 | 29/267 |
| `ratio 0.10` + `d<=3` | 0/11 | 12/267 |
| **`ratio 0.03` + `d<=3`** | **10/11** | **183/267** |

실측 ratio 중앙값은 속도에 반비례한다.

```text
slow   0.063
medium 0.047
fast   0.036
```

속도가 오르면 화면 전체 Event는 늘지만(active 중앙값 `256 -> 693 -> 944`) 표적
Cell의 Event는 그만큼 늘지 않아 표적의 몫이 줄어드는 물리적 특성이다.

**하나만 완화하면 효과가 없다.** `ratio`와 거리를 함께 적용해야 fast 통과가
`0/11 -> 10/11`이 된다. Validation/Test 조건은 현행 유지를 전제한다.

## 5. 요청 2 — 연속 Gate Validation fast 표본 확충

§5 항목 3을 신뢰 가능한 수준으로 보고하려면 현재 11 Frame으로는 부족하다.
빠른 움직임 위주 연속 시퀀스를 추가 촬영하고자 한다. 이 데이터는 Validation
용도이며 외부 Test 540개와 무관하다.

## 6. 사전 준비 상태 (투명 고지)

승인 시 즉시 진행할 수 있도록 사전 실험용 데이터를 촬영해 두었다.

```text
경로   ai/dataset_samples_target_v04_preapproval_relaxed_private
장수   512  (64 Cell x 8)
조건   ratio >= 0.03, 0 <= d <= 3
분포   d0 82 / d1 117 / d2 200 / d3 113
       ratio 중앙값 0.055, 이 중 381장(74%)은 현행 ratio 0.10이면 저장 불가
```

**공식 V05 비교, 납품 후보 학습, `model_v04` 정본 승격, Validation/Test에는 사용하지
않았다.** 다만 A 승인 전 탐색 실행 `relaxed_ratio03_d3`에서 이 세션 512장을 사용했고
d>=2 표본은 313장이었다. 해당 실행은 `best_epoch=1`의 폐기된 smoke run이다. 기존
"학습에 사용하지 않았다"는 절대 표현을 이 실제 이력에 맞게 정정한다.

## 7. 첨부 — A가 직접 검증 가능한 근거

`results/v05_relaxed_d1_ablation/` 는 `.gitignore` 대상이나 이번 건은 무효 초안을
정정하는 보고이므로 예외로 첨부했다.

| 파일 | 용도 |
|---|---|
| `strict_baseline_bal_history.json` | 300 epoch 궤적, 최종 지표 |
| `strict_baseline_bal_split.json` | Train/Validation 파일 목록 |
| `relaxed_d1_bal300_history.json` | 동일 |
| `relaxed_d1_bal300_split.json` | 동일 |
| `*_bal*_report.md` | 학습 설정 요약 |

`split.json` 두 개를 대조하면 Validation 512개가 두 실험에서 동일함을 파일 단위로
확인할 수 있다.

폐기한 실행도 함께 첨부했다. 선별했다는 오해가 없도록 전부 남긴다.

| 파일 | 폐기 사유 |
|---|---|
| `strict_baseline_w0_history.json` | 위치 지표만으로 선택해 Score AUC가 0.5 미만으로 붕괴 |
| `relaxed_d1_w0_history.json` | 동일. 이 실행에서는 relaxed가 fast `0.2727` 대 `0.0909`로 나왔으나 score head가 정상이 아니어서 근거로 쓰지 않는다 |
| `relaxed_d1_bal_history.json` | patience 80에 걸려 `best_epoch=1`로 조기 종료. strict와 학습량이 달라 공정 비교가 아님 |

## 8. 대기 상태

```text
[A가 4절을 승인하는 경우]
  -> ratio 0.03 + d<=3 조건으로 strict / relaxed 재비교
  -> FPR 비악화 확인 후 INT8 -> SCORE_TH/N/R -> 외부 Test

[A가 4절을 승인하지 않는 경우]
  -> 현행 Gate로는 fast Frame 학습이 구조적으로 불가능함을 근거로
     Event Window 또는 CNN 구조 CR 검토를 요청한다
```

회신 전까지 외부 Test를 실행하지 않고 `model_v03` 정본을 유지한다.

## 9. 커밋

```text
2b3ee11  [B][V05] Report relaxed-d1 ablation result to A
dc8319b  [B][V05] Attach relaxed-d1 ablation evidence for A
```
