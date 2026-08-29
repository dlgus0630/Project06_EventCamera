# B → A V06 Boundary-aware Training 변경 요청 #001

> **상태: B VERIFIED / SUBMITTED — A 승인 대기**  
> 이 문서는 A가 B의 보고 수치와 공개 산출물을 기준으로 정리한 초안을 B가 원본 JSON/CSV,
> 코드, 명령과 SHA-256에 대조하여 확인한 제출본이다.  
> B의 검증·제출은 A의 학습 승인을 의미하지 않는다. 별도 승인서가 오기 전에는 E3를 실행하지 않는다.

| 항목 | 내용 |
|---|---|
| 문서 ID | `B_TO_A_V06_BOUNDARY_TRAINING_CR_REQUEST_001` |
| 작성일 | 2026-08-29 |
| 발신 | B — Dataset / CNN / Quantization / Golden |
| 수신 | A — NPU RTL / SoC / PS Software / 최종 통합 |
| 상위 문서 | `A_TO_B_V06_AC_PRESERVING_MODEL_REDESIGN_001.md` |
| 직전 실행서 | `A_TO_B_V06_SAME_DAY_FINAL_DECISION_001.md` |
| 직전 회신 | `handoff/B_TO_A_V06_SAME_DAY_DECISION_001.md` |
| 요청 종류 | Training-only Loss 변경 승인 |
| 요청 범위 | 고정 후보 1개, FP32 1회; FP32 PASS 시만 INT8 |
| A/C 영향 | RTL·Register·Tensor·CNN 형상·좌표계 변경 없음 |
| 현재 정본 | `model_v03` 유지 |
| 요청 상태 | **A 승인 대기** |

---

## 0. AI에게 바로 입력할 제어 지시

이 문서를 받은 AI는 A의 서면 승인 전에 학습을 시작하지 않는다.

A가 승인하면 다음 순서만 수행한다.

1. Dataset Manifest, Frozen Split, Color Mask Config의 SHA-256을 재확인한다.
2. 기존 E2 exact-one-hot 실험의 초기 checkpoint·seed·설정을 그대로 재사용한다.
3. 변경 변수는 `distance_aware_neighbor_weight: 0.0 -> 0.25` 하나만 두어야 한다.
4. Candidate `E3_BOUNDARY_X1_FP32` 1개만 학습한다.
5. Validation은 기존 exact Cell Accuracy 및 p95 기준을 그대로 사용한다.
6. FP32가 PASS일 때만 PTQ INT8를 수행한다.
7. PTQ만 미달이면 기존 규격의 RTL-aware QAT 1회만 허용한다.
8. 본 후보가 실패하면 Soft Label weight sweep, 추가 Loss, 재촬영, 추가 Candidate를 실행하지 않는다.
9. 외부 Test 540개는 A의 별도 승인 전까지 열지 않는다.
10. 수치를 통과하지 못했는데 checkpoint나 명칭만 `PASS`, `FINAL`, `model_v04`로 승격하지 않는다.

---

## 1. 변경 요청 요약

B는 기존 E2 `Color-Masked Event + x1 TinyCNN` 실험에서 다음을 보고했다.

| 항목 | 실측 | Gate | 판정 |
|---|---:|---:|---|
| Validation Target Sample | `1,128` | — | — |
| Exact Cell Correct | `1,010` | — | — |
| Exact Cell Accuracy | `89.5390%` | `>=90%` | FAIL |
| Pixel Error Median | `0 px` | `<=4 px` | PASS |
| Pixel Error p95 | `8 px` | `<=8 px` | PASS |
| `d_cell=0` | `1,010` | — | — |
| `d_cell=1` | `118` | — | — |
| `d_cell>=2` | `0` | — | — |
| Color Gate TPR | `99.5833%` | `>=95%` | PASS |
| Color Gate FPR | `0%` | `<=1%` | PASS |

`ceil(0.90 * 1128) = 1016`이므로 현 Validation에서 exact 정답 6개가 추가되면 수치상 90% Gate를
넘는다. 다만 본 요청은 "6개는 반드시 개선된다"는 보장이 아니다.

### 1.1 근거 파일

```text
handoff/B_TO_A_V06_SAME_DAY_DECISION_001.md
results/v06_same_day/e2_mask_x1_fp32_metrics.json
results/v06_same_day/e2_mask_x1_error_histogram.json
results/v06_same_day/e2_mask_x1_per_frame.csv
results/v06_same_day/e2_mask_x1_history.json
results/v06_same_day/e2_mask_x1_checkpoint.pt
results/v06_same_day/decision_matrix.json
results/v06_same_day/manifest.sha256
```

Git 근거:

```text
증거 생성 커밋 : d29655bc097d5a7085df8e8b84fa814cfb2d3593
최종 회신 커밋 : d118d466ee8211113ed85dfcec1c3e0eb7a628ed
```

### 1.2 해석 제한

오답 118개가 모두 인접 Cell이라는 사실은 확인됐지만, 이 사실만으로 원인이 exact one-hot Cell
경계라고 확정하지 않는다.

공개 per-frame CSV 집계:

| 오답 방향 | Frame |
|---|---:|
| 세로 인접 | `89` |
| 가로 인접 | `26` |
| 대각 인접 | `3` |

세로 오답 편중은 Cell 경계 외에도 표적 이동 방향, Previous/Current 시점, Mask 평가와 연관될 수
있다. 따라서 본 후보는 원인을 확정하는 작업이 아니라 **인접 Cell을 학습 중 약하게 허용했을 때
독립 Validation exact 성능이 실제로 개선되는지 보는 통제 실험**이다.

---

## 2. 요청하는 정확한 변경

### 2.1 후보 ID

```text
Experiment ID : E3_BOUNDARY_X1_FP32
Profile ID    : DEMO_BLUE_01
Architecture  : x1 TinyCNN, 2->8->16->32->1
Input         : color_masked_event_v01, 64x64x2 signed INT8
Start         : weights/tiny_cnn_fp32_model_v03.pt
Seed          : 42
Candidate     : 1개
```

### 2.2 단 하나의 학습 변수

기존 E2:

```text
--loss hybrid
--distance-aware-neighbor-weight 0.0
```

요청 E3:

```text
--loss hybrid
--distance-aware-neighbor-weight 0.25
```

나머지 학습 설정은 E2와 동일하게 유지한다.

```text
init checkpoint       weights/tiny_cnn_fp32_model_v03.pt
localization_weight   8
score_weight          1
positive_margin       1
negative_margin       0.5
selection_mode        v06_pareto
selection_auc_weight  0
learning_rate         0.0002
epochs                 200
patience               200
seed                   42
split_strategy         session
balance_train_classes  true
augment_train_d4       true
evaluate_test          false
freeze_backbone        false
```

### 2.3 Loss 정의

정답 Cell의 기존 target weight를 `1.0`, Chebyshev `d=1` 인접 Cell의 상대 weight를 `0.25`로 두고
샘플별 합이 1이 되도록 정규화한 후 localization Cross Entropy에만 사용한다.

기존 구현 경로:

```text
ai/train.py
HybridDetectionLoss(distance_aware_neighbor_weight=0.25)
```

이 변경은 학습 target에만 적용한다. 다음은 그대로 유지한다.

- 모델 출력: 8x8 Heatmap 1채널
- 최종 추론: YX Raster `FIRST_MAX`
- 최종 정답: exact one-hot Cell
- 최종 Accuracy: exact Cell Accuracy
- 좌표 변환: `x=cell_x*8+4`, `y=cell_y*8+4`
- INT8 Weight/Golden/Requant 형식
- NPU·AXI·C 제어 인터페이스

### 2.4 이 변경이 CR인 이유

`A_TO_B_V06_SAME_DAY_FINAL_DECISION_001.md`는 Soft Label, 추가 Loss, 추가 Candidate를 금지했다. 따라서 코드에
이미 구현된 옵션이라도 A의 승인 없이 실행하지 않는다.

---

## 3. 동결할 데이터·코드·설정

| 항목 | 동결값 |
|---|---|
| Dataset Manifest SHA-256 | `519f254ad1117b845ecce62accabc0f2d05897f9cceac45ef6fcef4c45f2b895` |
| Frozen Split SHA-256 | `85881a95914736f777c6f0f892d9749fcf7fb0c29422b2d87e7139e23c4b2bec` |
| E2 Mask Config SHA-256 | `379a19068efc7e70db3d6f781006a7c526cda94af55e74b9188b5ffa510c51eb` |
| E2 FP32 Checkpoint SHA-256 | `849667c5928c1c40a6e1859fc3b4309e7c46b883ffc648ae1f8b60189ab041f2` |
| model_v03 Init Checkpoint SHA-256 | `7592abb6ee06a3b41650e8013aefc4f4dcfbb556d1fc3cc66e7e185ab627ff53` |
| `ai/train.py` SHA-256 | `37df9d59c67f4a65b58e61d0b7ced776902075bf276d86e5f9e795200c457ba7` |
| 실행 예정 명령 SHA-256 | `b2f05e4df898e73e561c274557f3c1b5299a4693d1f1bf396547f0aa6d838e06` |
| Train/Validation Session | `3 / 2` |
| Train/Validation Target Frame | `2,893 / 1,128` |
| Train/Validation No-target Frame | `599 / 599` |
| Train/Validation Session 중복 | `0` |
| Frame SHA 중복 | `0` |
| 외부 Test 540 사용 | `0` |
| Color Mask Config | `color_masked_event_v01` |
| HSV | `H=88..118`, `S>=120`, `V>=100` |
| Blob Area | `250..12000` |
| Dilation | 64x64 좌표 반경 4, ellipse 9x9, 1회 |

금지:

- Dataset 추가·삭제·재촬영
- Train/Validation Session 변경
- Validation 결과 확인 후 Split 변경
- HSV/Blob/Dilation 변경
- 임계·Epoch·Seed·Loss weight sweep
- 외부 Test 540을 Calibration/후보 선택에 사용

---

## 4. FP32 판정 Gate

다음을 모두 만족해야 `E3_BOUNDARY_X1_FP32_PASS`로 판정한다.

| 항목 | 정식 Gate |
|---|---:|
| Validation exact Cell Accuracy | `>=90%` |
| Validation pixel error median | `<=4 px` |
| Validation pixel error p95 | `<=8 px` |
| Validation 표본 0개 Cell | `0` |
| Train/Validation Session 중복 | `0` |
| Color Gate TPR | `>=95%` |
| Color Gate FPR | `<=1%` |

`>=92%`는 안정성을 위한 내부 목표일 뿐 PASS Gate를 바꾸지 않는다.

```text
90% 미만                     : FAIL
90% 이상 + 나머지 Gate PASS : 정식 FP32 PASS
92% 이상 + 나머지 Gate PASS : 목표 달성 표시 가능
```

반드시 E2 exact baseline과 동일 표에서 비교한다.

| 후보 | Train Acc | Validation Acc | median | p95 | `d=0/1/>=2` |
|---|---:|---:|---:|---:|---|
| E2 exact | `87.4525%` | `89.5390%` | `0` | `8` | `1010/118/0` |
| E3 boundary | | | | | |

---

## 5. FP32 PASS 후 INT8 절차

E3 FP32가 Gate를 통과하지 못하면 INT8/PTQ/QAT을 수행하지 않는다.

E3 FP32가 PASS이면 기존 A RTL 동일 PTQ를 수행한다.

| 항목 | INT8 Gate |
|---|---:|
| INT8 Validation exact Cell Accuracy | `>=90%` |
| INT8 pixel error median | `<=4 px` |
| INT8 pixel error p95 | `<=8 px` |
| FP32→INT8 Accuracy 하락 | `<=2 percentage points` |
| FP32/INT8 Cell Agreement | `>=97%` |
| A RTL 동일 Layer별 Integer Golden | PASS |

PTQ만 미달이면 E3 FP32 best checkpoint에서 RTL-aware QAT 1회를 허용할지 A의 승인 문서를
따른다. A가 본 요청에서 QAT까지 승인하면 후보 1개만 수행한다.

---

## 6. 실행 명령 초안

B는 자신의 저장소 경로와 실제 파일을 확인한 후 명령을 최종 서명한다. E2 명령에서
변경되는 학습 변수는 `--distance-aware-neighbor-weight 0.25`뿐이어야 한다.

```bash
PYTHONPATH=ai ./.venv/bin/python ai/train.py \
  --dataset-dir ai/v06_masked_private/demo_blue_01_target_train_004 \
  --additional-dataset-dir ai/v06_masked_private/demo_blue_01_target_train_supp_002 \
  --additional-dataset-dir ai/v06_masked_private/demo_blue_01_target_validation_002 \
  --no-target-dir ai/v06_masked_private/demo_blue_01_notarget_train_004 \
  --additional-no-target-dir ai/v06_masked_private/demo_blue_01_notarget_validation_006 \
  --init-checkpoint weights/tiny_cnn_fp32_model_v03.pt \
  --loss hybrid --localization-weight 8 --score-weight 1 \
  --positive-margin 1 --negative-margin 0.5 \
  --distance-aware-neighbor-weight 0.25 \
  --selection-mode v06_pareto --selection-auc-weight 0 \
  --learning-rate 0.0002 --epochs 200 --patience 200 --seed 42 \
  --split-strategy session --samples-per-cell 0 \
  --min-active-pixels 1 --max-active-pixels 8192 \
  --min-target-positive-pixels 0 --min-target-event-pixels 0 \
  --min-target-event-ratio 0 --min-train-target-event-ratio 0 \
  --no-require-target-positive-argmax --argmax-diagnostic-only \
  --balance-train-classes --no-evaluate-test --no-freeze-backbone \
  --augment-train-d4 \
  --output-model results/v06_boundary/e3_boundary_x1_checkpoint.pt \
  --pareto-output-dir results/v06_boundary/e3_boundary_x1_pareto \
  --split-manifest results/v06_boundary/e3_boundary_x1_split.json \
  --history-output results/v06_boundary/e3_boundary_x1_history.json \
  --report-output results/v06_boundary/e3_boundary_x1_report.md
```

실행 전 필수 확인:

```text
[x] ai/train.py의 --distance-aware-neighbor-weight 구현 경로 변경 없음
[x] E2와 동일 model_v03 init checkpoint SHA
[x] Dataset Manifest SHA 일치
[x] Frozen Split SHA 일치
[x] Color Mask Config SHA 일치
[x] 외부 Test Path 접근 0건
```

실행 예정 명령 원문은 `handoff/B_TO_A_V06_BOUNDARY_TRAINING_COMMAND_001.txt`에 고정했다.
체크 근거는 `results/v06_boundary/preapproval_checklist.json`에 기록했다. 출력 파일 경로를 E3
namespace로 분리한 것을 제외하면, 학습 동작 변수 차이는 neighbor weight `0.0 -> 0.25` 하나다.

---

## 7. 요청 후보 수와 중단 조건

승인 요청하는 후보는 정확히 하나다.

```text
E3_BOUNDARY_X1_FP32
distance_aware_neighbor_weight = 0.25
seed = 42
```

다음 중 하나면 즉시 종료한다.

- FP32 exact Cell Accuracy `<90%`
- FP32 p95 `>8 px`
- Split/Manifest/Mask SHA 불일치
- 외부 Test 접근 발견
- 학습 중 NaN/Inf
- E2 비교에서 실험 변수가 Loss weight 외에 추가로 바뀐 경우

실패 후 다음을 실행하지 않는다.

- `distance_aware_neighbor_weight` 0.05/0.1/0.5 sweep
- Label Smoothing 추가
- 재촬영
- Epoch 증가
- Random Init 후보
- x2/x4 후보
- Validation을 보고 HSV/Mask/Dataset 변경

---

## 8. B가 승인 후 제출할 결과

### 8.1 FP32 실패일 때

```text
handoff/B_TO_A_V06_BOUNDARY_TRAINING_RESULT_001.md
results/v06_boundary/e3_boundary_x1_history.json
results/v06_boundary/e3_boundary_x1_split.json
results/v06_boundary/e3_boundary_x1_fp32_metrics.json
results/v06_boundary/e3_boundary_x1_per_frame.csv
results/v06_boundary/e3_boundary_x1_error_histogram.json
results/v06_boundary/manifest.sha256
```

### 8.2 FP32·INT8 PASS일 때

```text
handoff/B_TO_A_V06_BOUNDARY_TRAINING_RESULT_001.md

weights/tiny_cnn_fp32_model_v04_demo_masked_boundary_x1.pt
weights/conv1_weight_int8.mem
weights/conv2_weight_int8.mem
weights/conv3_weight_int8.mem
weights/conv4_weight_int8.mem
weights/requant_M.mem
weights/scales.json

test_vectors/case00/
test_vectors/case01/
test_vectors/case02/

ai/color_masked_event.py
configs/color_masked_event_v01.json
results/v06_boundary/e3_boundary_x1_history.json
results/v06_boundary/e3_boundary_x1_split.json
results/v06_boundary/e3_boundary_x1_fp32_metrics.json
results/v06_boundary/e3_boundary_x1_int8_metrics.json
results/v06_boundary/e3_boundary_x1_per_frame.csv
results/v06_boundary/e3_boundary_x1_error_histogram.json
results/v06_boundary/manifest.sha256

b_deliver_v04_demo_masked_boundary_x1.zip
b_deliver_v04_demo_masked_boundary_x1.zip.sha256
```

PASS 후보의 표기:

```text
model_version    = model_v04_demo_masked_boundary_x1
profile_id       = DEMO_BLUE_01
demo_only        = true
input_preprocess = color_masked_event_v01
training_label   = boundary_neighbor_weight_0p25
final_evaluation = exact_cell
```

`model_v04 FINAL`로 승격하지 않으며, A가 독립 재현·INT8 Golden·RTL·보드 검증을 완료하기 전까지
`DEMO_ONLY candidate`로 유지한다.

---

## 9. B 자체 확인 및 서명

B는 A에게 제출하기 전에 다음을 직접 확인한다.

```text
[x] 본 문서의 수치가 B 원본 JSON/CSV와 일치한다.
[x] 학습 변수는 neighbor weight 0.25 하나다.
[x] E2와 동일 init/seed/split/mask/나머지 학습 설정을 사용한다.
[x] 최종 평가는 exact Cell Accuracy를 유지한다.
[x] 외부 Test 540개를 사용하지 않는다.
[x] A 승인 전에 실행하지 않는다.
[x] 실패하면 추가 Candidate 없이 종료한다.
```

```text
B 확인자          : B — dlgus0630
B 검증 근거 commit : fdeae4b1652c18d1154a9ae230cfb3863a86583f
B 확인 일시       : 2026-08-29T20:42:02+09:00
실행 예정 명령 SHA : b2f05e4df898e73e561c274557f3c1b5299a4693d1f1bf396547f0aa6d838e06
```

검증 근거 JSON SHA-256:
`15e349fb1e4f48c859562a4af00f0beedeadfa95a9be1889c929316f7f921758`

---

## 10. A 회신란

A는 다음 중 하나를 선택한다.

```text
[ ] APPROVED
    - E3_BOUNDARY_X1_FP32 1개
    - distance_aware_neighbor_weight=0.25
    - 동결 Dataset/Split/Mask/Init/Seed
    - exact Validation Gate 유지
    - FP32 PASS 시 PTQ, PTQ만 미달이면 QAT 1회

[ ] APPROVED WITH CONDITIONS
    조건: __________________________________________________________

[ ] REJECTED
    이유: __________________________________________________________
```

A의 회신은 별도 문서
`A_TO_B_V06_BOUNDARY_TRAINING_APPROVAL_001.md`로 제출한다. 본 요청서의 체크박스를 A가 직접
수정하여 승인서로 사용하지 않는다.
