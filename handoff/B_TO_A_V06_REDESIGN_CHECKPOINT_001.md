# B → A V06 재설계 Checkpoint #001

| 항목 | 내용 |
|---|---|
| 문서 ID | `B_TO_A_V06_REDESIGN_CHECKPOINT_001` |
| 작성일 | 2026-08-29 |
| 근거 문서 | `A_TO_B_V06_AC_PRESERVING_MODEL_REDESIGN_001` |
| 판정 | **FAIL-LOCALIZE** |
| 정본 | `model_v03 / weight_v03 / golden_v03 / testvec_v03` 보존 |
| 외부 Test | 실행 0건 / 학습 0건 / Calibration 0건 / 후보 선택 0건 |

**A 문서 §14 중단 조건 3번에 해당한다.** Random Init(R0)과 `model_v03` Init(R1) 모두
연속 위치 성능이 기준에 크게 미달했다. §14 지시에 따라 후보를 더 늘리지 않고 회신한다.

## 1. 자료 (§7.1)

```text
기존 17,616 Frame의 원본 영상 또는 previous/current Frame 쌍 보관:
[ ] 있음
[x] 없음 — Gate 통과 NPZ와 audit 합성 JPEG만 남음
```

| 확인 항목 | 상태 | 근거 |
|---|---|---|
| 원본 연속 Color 자료 존재 | NO | 원본 video/PNG/frame pair 미보존 |
| 기존 17,616 Frame 재생성 가능 | NO | 탈락 원본 미보존 |
| Camera-motion Target Train/Val 존재 | **YES** | Train 2 Session, Validation 2 Session 촬영 완료 |
| 기존 540 Color 원본 존재 | NO | 좌측 color + 우측 mask 합성 audit JPEG만 존재 |

기존 audit JPEG는 진단 참고용이며 lossless 원본 Color Frame으로 간주하지 않았다.
따라서 §11.3에 따라 기존 외부 540개로는 Color Presence Gate를 평가할 수 없다.

V06 신규 촬영분은 §7.2 권장 A 방식으로 **원본 Frame·index·timestamp·SHA를 전부 보존**한다.

## 2. Dataset

Session 단위로 Train/Validation을 분리했고 같은 연속 Session을 나누지 않았다.

| 구분 | Train | Validation |
|---|---:|---:|
| Session 수 | 9 | 8 |
| Target eligible Frame | 1,609 | 1,308 |
| No-target eligible Frame | 897 | 897 |
| Target camera fixed / moving | 1,018 / 591 | 731 / 577 |
| No-target camera fixed / moving | 598 / 299 | 598 / 299 |
| Target speed slow / medium / fast | 1,117 / 451 / 41 | 900 / 389 / 19 |
| Argmax d=0 / d=1 / d=2 / d>=3 | 635 / 571 / 12 / 391 | 393 / 488 / 76 / 351 |
| Cell coverage | 64 / 64 | 64 / 64 |

```text
Session 누수        0건 (Train/Validation Session ID 교집합 공집합)
외부 Test 학습 사용 0건
```

### 2-1. Frame 유효율 (§7.4 제외 사유 적용 결과)

촬영 중에는 Frame을 버리지 않고 Offline Builder에서만 제외했다. 제외 사유는 §7.4가 정한
학습 불가 조건(Label 검출 실패, Frame 손상/누락, Timestamp 역전, 형식 오류, 화면 밖,
Event 관측 불가)에 한정했다.

| Session | eligible / pair | 비율 |
|---|---:|---:|
| v06_tp_t1_train_r04 | 295 / 299 | 98.7% |
| v06_tp_t2_train_r02 | 296 / 299 | 99.0% |
| v06_tp_t3_train | 293 / 299 | 98.0% |
| v06_tp_t4_train | 298 / 299 | 99.7% |
| v06_tp_cell_fast_supp_train_001 | 287 / 299 | 96.0% |
| v06_tp_cell_5_7_supp_train_002 | 140 / 149 | 94.0% |
| v06_nt_n1/n2/n3_train | 299 / 299 each | 100.0% |
| **Train 합계** | **2,506 / 2,541** | **98.6%** |
| v06_tp_t1_val_r04 | 296 / 299 | 99.0% |
| v06_tp_t2_val | 298 / 299 | 99.7% |
| v06_tp_t3_val | 287 / 299 | 96.0% |
| v06_tp_t4_val | 290 / 299 | 97.0% |
| v06_tp_cell_supp_val_001 | 137 / 149 | 91.9% |
| v06_nt_n1/n2/n3_val | 299 / 299 each | 100.0% |
| **Validation 합계** | **2,205 / 2,242** | **98.3%** |

무표적 Session은 전부 `100.0%`이며 제외는 표적 Session에서만 발생했다. 최저는 Cell 보완
Session `91.9%`로, 두 Cell 사이를 빠르게 오가는 구간에서 Label 검출이 끊긴 Frame이다.
빠른 움직임이나 Camera 이동을 이유로 제외한 Frame은 없다.

외부 Test Lock은 `540`개, `training/calibration/candidate_selection=false`이며 archive
SHA-256 `27623a2641b7746c9da8cabc1241a7af30f8c28c32b3d056c38ac5bf92a00cf1`을 유지한다.

§7.4에 따라 Exact Argmax를 저장 Gate에서 제거했고 `d`는 진단으로만 기록한다. 빠른 움직임,
Camera Pan/Tilt, 방해물 동시 움직임 Frame을 Argmax 불일치를 이유로 제외하지 않았다.

## 3. Color Presence Gate Validation (§8.3) — 기준 통과

Validation 원본 Color Frame `2,250`장에서 측정했다. Test는 보지 않았고 Threshold를 Test로
조정하지 않았다.

| 실제/판정 | Present | Absent |
|---|---:|---:|
| Target 있음 | **1350** | 0 |
| Target 없음 | 2 | 898 |

```text
TPR / Recall   1.0000
FPR            0.0022   (2 / 900)
Precision      0.9985
FN             0건
```

Camera 조건별:

| 조건 | TPR | FPR |
|---|---:|---:|
| fixed | 1.0000 | **0.0000** |
| moving | 1.0000 | 0.0067 |

### FN / FP Frame 목록 (§8.3 필수 보고값)

```text
FN Frame : 0건
FP Frame : 2건
  ai/v06_raw_private/v06_nt_n3_val/frames/frame_000279.png
  ai/v06_raw_private/v06_nt_n3_val/frames/frame_000284.png
```

두 Frame 모두 `v06_nt_n3_val`(무표적, camera moving) Session이며 5 Frame 간격이다.
원본 이미지로 확인한 결과 **손에 든 검은 반사 물체가 순간적으로 청색으로 관측된 장면**이다.
기준(TPR>=95%, FPR<=1%)을 충족하므로 Threshold를 고정한다.

### 고정 Color Gate 값

```text
hue_low  88      hue_high 118        (OpenCV 0..179 domain)
saturation_minimum 120
value_minimum      100
minimum_area 250.0   maximum_area 12000.0
morphology kernel 3, open 1, close 1
largest valid blob 선택
```

Label 생성과 Runtime Presence가 동일 함수(`ai/color_presence_gate.py`)를 사용한다.

## 4. 모델 후보 결과 (§9.2) — 기준 미달

동일 Split·seed·Calibration(`target_plus_motion_negative`)에서 비교했다. INT8은 RTL 동일
경로(Q24, ties-away-from-zero, Layer clamp, Weight `[-127,127]`)로 계산했다.
Score threshold 영향을 제거하기 위해 진단값 `normal_score_th=-128`을 사용했다.

| 후보 | 초기화 / Label / 양자화 | FP32 acc | INT8 acc | Agreement | 하락pp |
|---|---|---:|---:|---:|---:|
| R0 | Random / exact / INT8 진단 | 0.6399 | 0.6254 | **0.9067** | 1.45 |
| **R1** | v03 / exact / INT8 진단 | **0.6483** | **0.6361** | 0.8830 | 1.22 |
| R2 | Random / soft / QAT | 0.5512 | 0.5650 | 0.8960 | **−1.38** |
| R3 | R1 / exact / QAT fine-tune | 0.6391 | 0.6307 | 0.8945 | **0.84** |

위치 오차와 Combined 지표는 네 후보가 동일하다.

| 후보 | median | p95 | TPR | FPR |
|---|---:|---:|---:|---:|
| R0 | 0 px | 40 px | 0.9725 | 0.0022 |
| R1 | 0 px | **48 px** | 0.9725 | 0.0022 |
| R2 | 0 px | 40 px | 0.9725 | 0.0022 |
| R3 | 0 px | 40 px | 0.9725 | 0.0022 |

- Random Init(R0)과 v03 Init(R1) 차이는 `+0.84pp`로 작다. v03 상속 성향이 주원인이 아니다.
- QAT는 목적한 효과를 보였다. R2는 INT8이 FP32보다 높고(하락 `−1.38pp`), R3는 하락
  `0.84pp`로 최소다. 그러나 절대 위치 정확도가 부족하다.
- Agreement는 네 후보 모두 기준 `97%`에 미달한다(`0.883~0.907`).
- 위치 median은 전 후보 `0 px`이나 p95는 `40~48 px`로 기준 `8 px`을 크게 초과한다.

### 4-1. Calibration 모드 비교 (§10.1)

R0 Train split으로 두 모드를 비교했다. Calibration에 외부 Test를 사용하지 않았다.

| Layer | mode | scale/LSB | p99 | max | max/p99 | saturation | zero 비율 |
|---|---|---:|---:|---:|---:|---:|---:|
| conv1 | target_only | 0.01775 | 1.746 | 2.254 | 1.291 | 0.0000 | 0.956 |
| conv1 | +motion_neg | 0.02623 | 2.826 | 3.332 | 1.179 | 0.0000 | 0.931 |
| conv2 | target_only | 0.01397 | 1.262 | 1.774 | 1.406 | 0.0000 | 0.897 |
| conv2 | +motion_neg | 0.02343 | 1.958 | 2.975 | 1.520 | 0.0000 | 0.875 |
| conv3 | target_only | 0.02506 | 2.243 | 3.183 | 1.419 | 0.0000 | 0.732 |
| conv3 | +motion_neg | 0.05390 | 3.418 | 6.846 | **2.003** | 0.0000 | 0.685 |
| conv4 | target_only | 0.13088 | 13.796 | 16.622 | 1.205 | 0.0000 | 0.699 |
| conv4 | +motion_neg | 0.19433 | 14.658 | **24.679** | 1.684 | 0.0000 | 0.637 |

Pre-clamp saturation은 두 모드·전 Layer에서 `0.0000`이다. 즉 clamp에 의한 정보 손실은 없다.

**다만 motion-negative를 추가하면 Activation 동적 범위가 넓어져 scale이 커진다.**

```text
scale 비율 (+motion_neg / target_only)
conv1 1.478   conv2 1.677   conv3 2.151   conv4 1.485
```

conv3는 outlier 비율도 `1.419 -> 2.003`으로 악화된다. 무표적 Frame의 강한 배경 Event가
max를 끌어올려 표적 Frame의 해상도를 희생시키는 구조다. 본 라운드는 A 문서 §10.1의 비교
요구에 따라 `target_plus_motion_negative`를 적용해 보고했으나, **Agreement 미달
(`0.883~0.907`)의 일부는 이 해상도 손실에서 올 가능성이 있다.** 위치 정확도가 기준에
도달한 뒤 다시 비교할 항목으로 기록한다.

### 4-2. §10.2 통과 기준 — 기존 strict 회귀 Dataset

§10.2의 네 기준은 **기존 strict 회귀 Dataset** 대상이므로 §11.2 Combined와 분리해
`ai/dataset_samples_target_v03_strict` `1,664` Sample에서 별도로 측정했다. Quantization
Scale은 §10.1대로 V06 Train split에서만 만들었고 회귀 Dataset은 Calibration에 넣지 않았다.
외부 Test 경로 혼입은 코드에서 차단한다.

| 후보 | FP32 acc | INT8 acc | MAE(px) | Agreement | 하락pp | 판정 |
|---|---:|---:|---:|---:|---:|:--:|
| R0 | 0.6851 | 0.6677 | 5.726 | 0.9099 | 1.74 | FAIL |
| R1 | 0.7374 | 0.7091 | 5.183 | 0.8960 | **2.82** | FAIL |
| R2 | 0.6478 | 0.6394 | 6.442 | 0.8852 | **0.84** | FAIL |
| **R3** | **0.7470** | **0.7236** | **4.793** | 0.8978 | 2.34 | FAIL |

기준 대비:

| 지표 | 기준 | 최선 실측 | 미달폭 |
|---|---:|---:|---:|
| INT8 Cell Accuracy | >=95% | 72.36% (R3) | −22.6pp |
| INT8 Target Mean MAE | <=1.0 px | 4.793 px (R3) | 4.8배 |
| FP32/INT8 Agreement | >=97% | 90.99% (R0) | −6.0pp |
| FP32→INT8 하락 | <=2 pp | 0.84pp (R2) | 통과 |

**네 후보 모두 FAIL이다.** 세 기준(INT8 Accuracy, MAE, Agreement)은 전 후보 미달이고,
하락 기준은 R0·R2만 통과한다(R1 `2.82pp`, R3 `2.34pp` 초과).

strict 회귀 Dataset은 v03 시절 엄격한 정렬 Gate를 통과한 Frame이라 V06 연속 Validation보다
점수가 높다(R3 기준 `0.7470` 대 `0.6391`). 그럼에도 기준 `95%`에는 크게 못 미친다.

## 5. Combined 기준 대비 (§11.2)

§10.2와 §11.2는 대상 Dataset이 다르므로 분리해 보고한다. 아래는 V06 연속 Validation
`1,308` Frame 기준이다. R3 기준이며 네 후보의 통과/실패 패턴은 동일하다.

| 지표 | 기준 | 실측 | 판정 |
|---|---:|---:|:--:|
| Target-present TPR | >=95% | 97.25% | PASS |
| No-target FPR | <=1% | 0.22% | PASS |
| **Target Cell Accuracy** | **>=90%** | **63.07%** | **FAIL** |
| 위치 median | <=4 px | 0 px | PASS |
| **위치 p95** | **<=8 px** | **40 px** | **FAIL** |
| **무표적 false activation** | **0 / 3 seq** | 2 frame | **FAIL** |
| 표적 acquisition | 3 / 3 seq | 3 / 3 | PASS |
| 최초 통과 <=5 frame | 전 sequence | 충족 | PASS |

`combined_gate_pass = false`.

무표적 false activation 실패는 §3의 Color Gate FP 2건과 동일한 Frame이며 모델 오류가 아니다.
**실질 블로커는 위치 정확도 하나다.**

## 6. 실패 원인 진단

기준 미달 원인을 좁히기 위해 R1로 Validation 표적 `1,308` Frame을 추론하고 Frame
Metadata별로 정답률을 분해했다. 전체 정답률 `64.8%`.

### 6-1. 속도는 원인이 아니다

| 속도 | n | 정답률 |
|---|---:|---:|
| slow | 900 | 65.0% |
| medium | 389 | 64.5% |
| fast | 19 | 63.2% |

V05에서 가정했던 "빠른 움직임 취약"은 V06 Dataset에서 성립하지 않는다.

### 6-2. Camera 이동도 원인이 아니다

| 조건 | n | 정답률 |
|---|---:|---:|
| fixed | 731 | 63.1% |
| moving | 577 | 67.1% |

이동 조건이 오히려 소폭 높다.

### 6-3. Cell별 학습량은 Cell별 정확도를 설명하지 못한다

Cell당 Train Frame은 최소 `2`, 최대 `103`, 중앙값 `23`으로 불균형하다. 그러나 Validation
5장 이상인 61개 Cell에서 Train 장수와 정답률의 상관계수는 `r = +0.102`로 사실상 무상관이다.

| Train 장수 | Cell 수 | 평균 정답률 |
|---|---:|---:|
| <15 | 21 | 61.1% |
| 15~29 | 18 | 60.9% |
| 30~49 | 17 | 67.9% |
| >=50 | 5 | 55.3% |

Cell 단위 데이터 보강만으로 해결된다는 근거가 없다.

### 6-4. 실제로 신호가 있는 두 조건

| 조건 | n | 정답률 |
|---|---:|---:|
| **target_event_ratio >= 0.2** | 454 | **77.3%** |
| target_event_ratio < 0.2 | 854 | 56.8~60.3% |
| target_marker_area < 3000 | 822 | 69.1% |
| target_marker_area >= 3000 | 424 | 57.5% |

표적이 전체 Event에서 차지하는 비중이 클수록 정확하다. 마커가 과도하게 크면 여러 Cell에
걸쳐 오히려 나빠진다.

**다만 조건이 가장 좋은 구간(ratio>=0.2)에서도 `77.3%`로 기준 `90%`에 `12.7pp` 부족하다.**

### 6-5. 오차의 절반은 인접 Cell이다

| 오답 거리 | 건수 | 비율 |
|---|---:|---:|
| 1 | 173 | 37.6% |
| 2 | 61 | 13.3% |
| 3 | 95 | 20.7% |
| 4 이상 | 131 | 28.5% |

`median 0 px / p95 40 px`는 이 구조에서 나온다. 오차의 `37.6%`가 1 Cell 오차이므로 8x8
Heatmap에서 마커가 Cell 경계에 걸칠 때의 해상도 한계가 상당 부분을 차지한다.

Heatmap Cell 하나가 64x64 추적 좌표계에서 `8 px`이므로 `p95 <= 8 px`는 **95% Frame이
1 Cell 이내**여야 한다는 요구다. 실측 누적은 다음과 같다.

```text
정확(0 Cell)      848 / 1308   64.8%
1 Cell 이내 누적 1021 / 1308   78.1%     <- 요구치 95%
```

즉 p95 기준을 충족하려면 1 Cell 이내 비율을 `78.1% -> 95%`로 올려야 한다.

## 7. 후보 선택 — §9.5 우선순위 적용

§9.5 순위를 그대로 적용하면 1순위와 2순위가 상충한다.

| 우선순위 | 지표 | 1위 | 비고 |
|---:|---|---|---|
| 1 | present=1 Target Frame INT8 Cell Accuracy | **R1** (0.6361) | R3 0.6307, R0 0.6254, R2 0.5650 |
| 2 | 연속 위치 median / p95 | R0·R2·R3 (0 / 40 px) | **R1이 0 / 48 px로 최하** |
| 3 | FP32→INT8 Accuracy 하락 | **R2** (−1.38pp) | R3 0.84, R1 1.22, R0 1.45 |
| 4 | NPU Score AUC / FPR | 전 후보 동일 (0.9725 / 0.0022) | 변별력 없음 |

1순위 최선인 R1이 2순위에서 유일하게 `48 px`로 최하다. §9.3에 따라 임의로 하나를 FINAL로
처리하지 않고 Pareto 상태로 보고한다. §10.2 strict 회귀에서는 R3가 세 지표(FP32/INT8
Accuracy, MAE)에서 최선이나 하락 기준 `2.34pp`로 미달한다.

```text
Pareto 보존 checkpoint (§9.5 최소 2개)
  weights/v06_candidates/r1_v03_exact.pt      1순위 최선
  weights/v06_candidates/r3_r1_exact_qat.pt   2·3순위 균형, strict 회귀 최선
```

어느 후보도 §10.2와 §11.2를 동시에 통과하지 못하므로 최종 선택은 수행하지 않는다.

## 8. 판정과 근거

```text
B 판정: 구조 변경 CR 필요
```

- **FAIL-LOCALIZE.** Target-present 연속 위치 정확도 `63.07%`(기준 `90%`),
  p95 `40 px`(기준 `8 px`).
- FAIL-COLOR 아님. Color Gate는 TPR `100%`, FPR `0.22%`로 통과했다.
- FAIL-INT8 단독 아님. §13 STEP 5의 FAIL-INT8 정의는 "FP32 통과, INT8 양자화 미달"인데
  **FP32 자체가 두 Dataset 모두에서 미달**이므로 이 분류에 해당하지 않는다. 다만 §10.2
  네 기준은 전 후보 FAIL이며 Agreement는 두 Dataset 모두 `0.885~0.910`으로 `97%`에
  미달한다. R1·R3는 strict 회귀에서 하락 기준 `2pp`도 초과한다(`2.82` / `2.34`).
- FAIL-SPEC 아님. 시연 환경에 혼동 가능한 동일 파란 마커는 존재하지 않는다.
- FAIL-DATA 판단 유보. §6-3에서 Cell 단위 데이터 보강 효과의 근거를 찾지 못했다.

§14 해당 조건: **3번**(Random Init과 v03 Init 모두 크게 미달), **7번**(Layer/Channel/
Objectness Head 변경 없이 통과 불가로 판단).

## 9. A에게 문의할 사항

§4.2에 따라 코드를 먼저 고치지 않고 CR 필요 항목으로 회신한다.

1. **8x8 출력 해상도.** 오차의 `37.6%`가 1 Cell 오차다. 현재 Cell 하나가 원본 `8x8 px`에
   대응하므로 p95 `8 px` 기준은 인접 Cell 오차 1회를 거의 허용하지 않는다. 기준과 출력
   해상도가 정합하는지 A의 확인이 필요하다.
2. **Objectness/좌표 회귀 Head.** Cell 분류만으로 sub-cell 정밀도를 얻을 수 없다. Head
   추가는 §4.2 금지 항목이므로 A 승인이 필요하다.
3. **Event Window.** 인접 2 Frame 차분만으로는 느린 구간에서 표적 Event가 희박하다.
   Window 확장은 Tensor 의미 변경이므로 A 승인이 필요하다.
4. **Combined 기준 재검토.** 위 셋을 모두 유지한다면 `Cell Accuracy >= 90%`와
   `p95 <= 8 px`가 현재 형상에서 달성 가능한 수치인지 A의 판단을 요청한다.

B가 추가로 시도할 수 있는 것은 데이터 품질 개선(§6-4 기준으로 `target_event_ratio`를
높이는 촬영)이며, 최대 기대치는 `77.3%` 부근으로 기준에 미달한다.

## 10. 완료 정의 대비 (§18)

```text
[x] A NPU RTL 구조 변경 0건
[x] C RTL 변경 0건
[x] Register Map 변경 0건
[x] Tensor/Weight/Golden 형식 변경 0건
[x] Color Presence Gate 독립 Validation 완료
[x] Camera-motion Target Validation 포함        Validation moving 577 Frame
[x] Random Init 후보 포함                        R0, R2
[x] QAT 또는 RTL-aware Fake-Quant 후보 포함      R2, R3
[ ] FP32/INT8 연속 위치 기준 통과                 §11.2 Cell Acc 63.07% / p95 40px
[ ] §10.2 strict 회귀 기준 통과                    INT8 72.36% / MAE 4.79px / Agr 0.898
[ ] Combined TPR/FPR/위치 기준 통과               위치 3개 항목 미달
[x] 외부 Test 조기 사용 0건
[ ] model_v04 전달물 전체 SHA 검증               FINAL 아니므로 미생성
```

4개 항목이 미충족이므로 본 회신은 `FINAL`이 아니라 **`INTERIM`**이다.

## 11. 평가 3층 분리 결과 (§11.1)

| 층 | 대상 | 결과 | 판정 |
|---|---|---|:--:|
| A. Color Presence Gate | 원본 Color Frame 2,250 | TPR 1.0000 / FPR 0.0022 / Precision 0.9985 | **PASS** |
| B. NPU Localization | Target-present Event Tensor 1,308 | FP32 0.6483 / INT8 0.6361 / Agreement 0.8830 (R1) | **FAIL** |
| C. Combined System | color_present && int8_score > th | TPR 0.9725 / FPR 0.0022 / Cell Acc 0.6307 | **FAIL** |

NPU 단독 no-target FPR과 Combined FPR을 같은 숫자로 적지 않았다. 위 FPR `0.0022`는
Combined 기준이며 Color Gate FP 2건에서 비롯한다.

## 12. 보존 상태

```text
model_v03 정본        보존 (덮어쓰기 0건)
기존 V04 후보 결과    보존
V05 이력 문서         보존
A/C 소유 RTL·Driver   수정 0건
Register Map 변경     0건
Tensor/Layer 형상     변경 0건
외부 Test 540개       실행 0건
```

## 13. 회신 체크박스 (§19)

```text
[x] 문서 전체 확인
[x] 현재 정본 model_v03 보존
[x] 기존 V04 후보 결과 보존
[x] 원본 자료 존재 여부 회신
[x] 수집과 선별 경로 분리
[x] Color Presence Gate 공통 함수 구현
[x] Camera-motion Dataset 포함
[x] Random Init 대 v03 Init 비교
[x] QAT/Fake-Quant INT8 검증
[ ] Validation에서 Threshold/Checkpoint Lock  — Color Threshold만 고정, 모델 미달로 보류
[x] A 확인 전 외부 Test 미실행
[x] PASS일 때만 FINAL 패키징 — PASS 아니므로 미실행
```

```text
B 판정: 구조 변경 CR 필요
근거 문서: B_TO_A_V06_REDESIGN_CHECKPOINT_001.md
```
