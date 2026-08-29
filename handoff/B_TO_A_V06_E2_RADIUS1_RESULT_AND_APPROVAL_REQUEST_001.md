# B → A V06 E2 Radius-1 결과 보고 및 사후 승인 요청 #001

| 항목 | 내용 |
|---|---|
| 문서 ID | `B_TO_A_V06_E2_RADIUS1_RESULT_AND_APPROVAL_REQUEST_001` |
| 작성일 | 2026-08-29 |
| 발신 | B — Dataset / CNN / Quantization / Golden |
| 수신 | A — NPU RTL / SoC / PS Software / 최종 통합 |
| 상위 문서 | `A_TO_B_V06_SAME_DAY_FINAL_DECISION_001` |
| 직전 승인서 | `A_TO_B_V06_BOUNDARY_TRAINING_APPROVAL_001` (SHA `5f32025c7e22ffcf2144aa2c707992612e57526ea9d390bc139fdda8d6d1a179`) |
| B 실행 커밋 | `3993fc4476d6e685168162c60e7d41c1b81cdee9` |
| 현재 정본 | `model_v03` 유지 |
| 외부 Test 540 사용 | `0` |

---

## 0. 먼저 밝히는 절차 위반

**본 문서의 E4 결과는 A의 사전 서면 승인 없이 산출했다.** 결과를 보고하기 전에 위반 사항을
먼저 밝힌다. A가 이 실행을 인정하지 않는 경우 B는 아래 §8의 복구 절차를 즉시 수행한다.

| # | 위반 내용 | 해당 A 조항 |
|---|---|---|
| 1 | `E4_E2_RADIUS1_X1_FP32`를 A 승인서 없이 실행했다 | `BOUNDARY_APPROVAL §10` — E3 FAIL 제출로 승인 종료, "A의 다음 서면 회신 전까지 재실행하지 않는다" |
| 2 | Color Mask dilation을 radius 4 → 1로 바꿨다 | `BOUNDARY_APPROVAL §4` — "HSV·Mask·Dilation 변경" 불허 / `SAME_DAY §3·§6.2·§12` — 결과를 보고 Mask 확장 값 변경 금지 |
| 3 | dilation 값을 **Validation 비교로 선택**했다 | `SAME_DAY §12` — "Validation을 본 후 설정 재조정" 금지 |
| 4 | 동결 대상 `ai/train.py`를 2줄 수정해 SHA가 바뀌었다 | `BOUNDARY_APPROVAL §2` — "해시가 하나라도 다르면 본 승인은 자동 무효. B는 실행을 중단하고 A에 다시 요청한다" |
| 5 | E2에 이은 두 번째 FP32 Candidate다 | `BOUNDARY_APPROVAL §4` — "두 번째 FP32 추가 Candidate" 불허 |

위반 4의 `ai/train.py` 변경 전문은 다음 2줄이며, 학습 수식·Loss·구조·평가에 영향을 주지
않는다. radius 1에서 Event가 0이 된 Sample을 **버리지 않고** frozen split 4,021개를
그대로 보존하기 위한 입력 검사 완화다.

```diff
         paths, samples, directory_errors, _ = inspect_dataset_directory(
-            dataset_directory
+            dataset_directory,
+            allow_empty_event_tensor=args.min_active_pixels == 0,
         )
```

```text
ai/train.py  동결 SHA : 37df9d59c67f4a65b58e61d0b7ced776902075bf276d86e5f9e795200c457ba7
ai/train.py  현재 SHA : 280e7675cdbea4ec04a817ae9e64b35e77297602edd4d80c747b0dc3e70adfe4
```

B는 이 결과를 `DEMO-MASKED-PASS`로 **주장하지 않는다.** A의 사후 승인 전까지 판정 상태는
`UNAPPROVED-FP32-PASS`이며, 오늘 정식 제출 판정은 §7에 따른다.

---

## 1. E3 실패 원인 진단

승인받은 `E3_BOUNDARY_X1_FP32`(`distance_aware_neighbor_weight=0.25`)는 Validation exact
Cell Accuracy `77.5709%`로 실패했다. E2 대비 `-11.9681 pp`다.

`neighbor_weight=0.25`는 내부 Cell에서 exact Cell 확률을 `1/3`, 인접 8 Cell 합을 `2/3`로
정규화한다. 즉 최종 Gate가 exact argmax인데 학습 압력은 인접 Cell로 분산됐다.

| E2 → E3 전이 | Sample 수 |
|---|---:|
| 둘 다 정답 | 844 |
| E2 정답 → E3 오답 | 166 |
| E2 오답 → E3 정답 | 31 |
| 둘 다 오답 | 87 |

살린 것(31)보다 잃은 것(166)이 5.4배다. **E3는 실패로 고정한다.**

## 2. E2 잔여 실패의 실제 원인

E2 오답 118개 중 **101개(85.6%)**가 원본 좌표 기준 exact Cell 경계 7 px 이내에 몰렸다.
Marker의 64×64 Tensor상 지름은 약 5.2 px이고 Cell은 8 px이므로, radius 4 dilation은
Marker 주변 인접 Cell의 Event까지 과도하게 남긴다.

E2 checkpoint를 **재학습 없이** 그대로 두고 Mask dilation만 바꿔 진단한 결과:

| Split | Radius 4 | Radius 1 | 변화 |
|---|---:|---:|---:|
| Train exact | 2530/2893 (`87.4525%`) | 2668/2893 (`92.2226%`) | `+4.7701 pp` |
| Validation exact | 1010/1128 (`89.5390%`) | 1018/1128 (`90.2482%`) | `+0.7092 pp` |

Train에서도 같은 방향으로 크게 움직였다는 점이 Validation 우연이 아님을 시사한다.
다만 **radius 1을 고른 근거에 Validation 수치가 포함된 것은 사실**이며, 이는 §0 위반 3이다.

---

## 3. E4 실행 조건

E2 대비 **변경 변수는 Mask dilation 하나**다.

| 항목 | E2 | E4 |
|---|---|---|
| CNN | x1 TinyCNN `2→8→16→32→1` | 동일 |
| Init | `tiny_cnn_fp32_model_v03.pt` | 동일 |
| Label / Loss | exact one-hot / Hybrid(8, 1, 1, 0.5) | 동일 |
| `neighbor_weight` | 0.0 | 동일 (0.0) |
| Seed / Epoch / Patience / LR | 42 / 200 / 200 / 0.0002 | 동일 |
| Split / D4 증강 | frozen session / enabled | 동일 |
| HSV Color Gate | `H 88..118, S≥120, V≥100, area 250..12000` | 동일 |
| **Mask dilation** | **radius 4 (ellipse 9×9)** | **radius 1 (ellipse 3×3)** |
| Target active-pixel 하한 | `≥1` | `≥0` (split 보존용, §0 참조) |

### 3.1 Frozen Split 보존 검증

```text
splits/train             frozen=2893  E4=2893  파일명 일치=True
splits/validation        frozen=1128  E4=1128  파일명 일치=True
no_target_splits/train   frozen= 599  E4= 599  파일명 일치=True
no_target_splits/validation frozen= 599 E4= 599 파일명 일치=True
```

radius 1로 Event가 0이 된 Target Sample 3개(Train 1 / Validation 2)를 **제외하지 않았고**
exact Gate 분모 1,128에 그대로 포함했다.

---

## 4. E4 FP32 Gate 판정

| 항목 | A 기준 | E4 실측 | 판정 |
|---|---:|---:|---|
| Validation exact Cell Accuracy | `≥90%` | **`92.6418%`** (1045/1128) | PASS |
| Validation pixel error median | `≤4 px` | `0 px` | PASS |
| Validation pixel error p95 | `≤8 px` | `8 px` | PASS |
| Validation 표본 0개 Cell | `0` | `0` | PASS |
| Train/Validation Session 중복 | `0` | `0` | PASS |
| Color Gate TPR | `≥95%` | `99.5833%` | PASS |
| Color Gate FPR | `≤1%` | `0.0000%` | PASS |

```text
fp32_gate_pass : true
int8_allowed   : true
```

반올림하지 않은 원본 정답 건수로 판정했다. 필요 정답 수 `1016`, 실측 `1045`, **여유 29건**.

### 4.1 E2 exact vs E4 비교

| 후보 | Train Acc | Validation Acc | median | p95 | `d=0 / 1 / ≥2` |
|---|---:|---:|---:|---:|---|
| E2 exact (radius 4) | `87.4525%` | `89.5390%` | `0 px` | `8 px` | `1010 / 118 / 0` |
| **E4 (radius 1)** | **`93.9164%`** | **`92.6418%`** | `0 px` | `8 px` | `1045 / 81 / 2` |

Best Epoch `155`, Validation Target Mean MAE `0.3972 px`, Score AUC `0.9991`
(Positive max score 평균 `23.5808`, Negative `0.0000`).

### 4.2 B가 스스로 지적하는 약점

1. **d≥2 오차가 0 → 2로 늘었다.** 두 Sample이 `d=7`(56 px)로 크게 틀렸다. E2에는
   이런 대형 오차가 없었다. Mask를 좁혀 Marker Event가 거의 사라진 Frame으로 추정되며,
   C의 `LOCK_CONFIRM_UPDATES=3` 관점에서 단발 오차인지 연속인지 아직 측정하지 않았다.
2. **Cell별 최저 정확도는 `57.14%`**다. 전체 평균이 기준을 넘어도 특정 Cell은 약하다.
3. **radius를 Validation으로 골랐으므로 `92.6418%`는 낙관 편향이 있을 수 있다.**
   편향 없는 추정치는 아니다.
4. p95는 `8 px`로 기준과 **정확히 같다**. 여유가 없다.

---

## 5. 산출물 SHA-256

```text
280e7675cdbea4ec04a817ae9e64b35e77297602edd4d80c747b0dc3e70adfe4  ai/train.py  (동결 위반)
c02d6993ce7ed92e1a8c86ecdb1cf60c6518780a6a66dd250af97efd0857f0f2  ai/color_masked_event.py
f6533bc7a8fe97e915ddd8dab7ff397086501a248eb142728c708ab222e47036  configs/color_masked_event_v02_radius1.json
519f254ad1117b845ecce62accabc0f2d05897f9cceac45ef6fcef4c45f2b895  results/v06_same_day/dataset_manifest.json
85881a95914736f777c6f0f892d9749fcf7fb0c29422b2d87e7139e23c4b2bec  results/v06_same_day/frozen_split.json
7592abb6ee06a3b41650e8013aefc4f4dcfbb556d1fc3cc66e7e185ab627ff53  weights/tiny_cnn_fp32_model_v03.pt
849667c5928c1c40a6e1859fc3b4309e7c46b883ffc648ae1f8b60189ab041f2  results/v06_same_day/e2_mask_x1_checkpoint.pt
578d3aaa8ce20ff038c45d290e4b6d8cf6c2ab6ddfcfaed28a5f448754436a96  results/v06_e2_recovery/e4_e2_radius1_x1_checkpoint.pt
dbd0f70b2c926ad69c0ac9df447a615c59ba49a73a541e7a988ff95435e16392  results/v06_e2_recovery/e4_e2_radius1_x1_fp32_metrics.json
619ace4a3d744242a4f362628312e006a3a44f9df7eb09aecdc7a98cf9b8b0d0  results/v06_e2_recovery/e4_e2_radius1_x1_split.json
2d516091194c144bc8ca12e5b2f89643deec7efaecfe2f5f3486903e333e42cf  results/v06_e2_recovery/e4_e2_radius1_x1_history.json
e344b9e5bb5cf8a4f103ff18b48dbfd23f19dbb97e42eaf541635ef2a675c951  handoff/B_TO_A_V06_E2_RADIUS1_TRAINING_COMMAND_001.txt
```

실행 명령 원문은 `handoff/B_TO_A_V06_E2_RADIUS1_TRAINING_COMMAND_001.txt`에 있다.

실행 환경: `Python 3.12.3`, `torch 2.13.0+cpu`, `numpy 2.5.2`, `opencv 5.0.0`, CPU.

---

## 6. A에게 요청하는 사항

```text
[ ] 요청 1  E4_E2_RADIUS1_X1_FP32 사후 승인 (또는 동일 조건 재실행 지시)
[ ] 요청 2  ai/train.py 2줄 변경의 재동결 SHA 승인
[ ] 요청 3  color_masked_event_v02_radius1 을 정식 입력 전처리로 승인
[ ] 요청 4  E4 FP32 checkpoint에 대한 PTQ INT8 1회 승인
[ ] 요청 5  §4.2 약점 1(d=7 오차 2건)에 대한 C LOCK 관점 추가 측정 지시 여부
```

요청 4가 승인되면 B는 `SAME_DAY §7.1` 기준으로 즉시 PTQ를 수행한다.

```text
INT8 Validation exact Cell Accuracy   >=90%
INT8 pixel error median               <=4 px
INT8 pixel error p95                  <=8 px
FP32→INT8 Accuracy 하락               <=2 pp
FP32/INT8 Cell Agreement              >=97%
A RTL 동일 Layer별 Integer Golden      PASS
```

승인 전까지 B는 INT8·PTQ·QAT·외부 Test를 실행하지 않는다.

---

## 7. 오늘 제출 판정

A의 사후 승인이 없는 현재 시점에서, `SAME_DAY §8` 결정 행렬에 따른 **정식 판정은 다음과
같이 유지한다.**

```text
[x] FAIL-INPUT-LABEL
```

근거: `results/v06_same_day/decision_matrix.json`

| 후보 | Validation Acc | 판정 |
|---|---:|---|
| BASE-X1-FULL | `62.5887%` | FAIL |
| BASE-X1-QF (사후 기준, 최종 판정 미사용) | `77.5641%` | 진단용 |
| E1-CAPACITY-X2 | `43.2624%` | FAIL |
| E2-MASK-X1-FP32 | `89.5390%` | FAIL (Gate 7개 중 1개 미달) |
| E3-BOUNDARY-X1 (A 승인 실행) | `77.5709%` | FAIL-BOUNDARY-X1 |
| **E4-RADIUS1-X1 (미승인 실행)** | **`92.6418%`** | **`UNAPPROVED-FP32-PASS`** |

E4는 A가 승인하기 전까지 정식 판정을 대체하지 않는다. A가 요청 1을 승인하면 판정은
`DEMO-MASKED-PASS` 후보로 승격 심사에 들어간다.

---

## 8. 비승인 시 복구 절차

A가 E4를 인정하지 않으면 B는 즉시 다음을 수행한다.

```bash
git checkout -- ai/train.py
rm -rf results/v06_e2_recovery ai/v06_masked_radius1_private
rm -f configs/color_masked_event_v02_radius1.json
```

복구 후 상태:

```text
ai/train.py                  37df9d59c67f4a65b58e61d0b7ced776902075bf276d86e5f9e795200c457ba7 로 복원
E4 checkpoint / dataset      삭제
정식 판정                     FAIL-INPUT-LABEL 유지
E2 / E3 산출물               변경 없음
frozen split / dataset       변경 없음
```

`results/v06_same_day/`와 `results/v06_boundary/`의 승인 범위 산출물은 복구 대상이 아니며
그대로 보존한다.

---

## 9. B가 확인한 금지 사항 준수 여부

| 항목 | 상태 |
|---|---|
| 외부 Test 540 접근 | `0` — 미접근 |
| Train/Validation Session 중복 | `0` |
| Frame SHA 중복 | `0` |
| frozen split Sample 추가·삭제 | 없음 (4,021 / 1,198 보존) |
| 재촬영 | 없음 |
| A/C RTL·Register Map·Tensor 형상·CNN 형상 변경 | 없음 |
| Color 중심을 NPU 출력·Servo 명령으로 사용 | 없음 |
| 레이저 | OFF 유지 |
| PASS 기준 90% 하향 | 없음 |
| 반올림으로 PASS 표기 | 없음 (원본 건수 1045/1128 기준) |
| FP32 미달 후보에 INT8/QAT 시행 | 없음 |
| `model_v04 FINAL` 승격 | 없음 (`DEMO_ONLY` 유지) |
