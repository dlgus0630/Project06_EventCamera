# 다음 AI 내부 인수인계 — V06 당일 최종 판정 #001

> 내부 실행 문서다. A에게 보내는 최종 회신은
> `handoff/B_TO_A_V06_SAME_DAY_DECISION_001.md`로 별도 작성한다.

| 항목 | 현재 상태 |
|---|---|
| 작성 시각 | 2026-08-29 19:39 KST 이후 |
| 저장소 | `/home/dlgus0630/workspace/AI/Project06_EventCamera` |
| Branch / HEAD | `main` / `3c16213ba04c4684c3e7b7ee41cdfb25b03e394f` |
| `origin/main` | `f7790439f20d630a9c9adba3a9fdf461090023bf` |
| 최우선 A 문서 | `A_TO_B_V06_SAME_DAY_FINAL_DECISION_001.md` |
| 현재 실행 프로세스 | **없음** (`ps`로 확인) |
| 현재 단계 | STEP 0/1 대부분 완료, E2 Masked Dataset 생성 완료, E2 FP32 학습 전 |
| 외부 Test 540 | 사용 0건, 계속 금지 |
| 재촬영 | **금지** — A 다음 판정 전까지 수행하지 않음 |

## 1. 가장 먼저 읽을 최종 지침

```text
/home/dlgus0630/Downloads/A_TO_B_V06_SAME_DAY_FINAL_DECISION_001.md
SHA-256 f2d839df6144a5911b7fdcfe26ef3ab60686865eb0a6f06f577d0815c1746db4
```

이 문서가 2026-08-29 당일 실행 순서와 종료 조건에서 이전 두 문서보다 우선한다.

근거로 보존할 상위 문서:

```text
/home/dlgus0630/Downloads/A_TO_B_V06_AC_PRESERVING_MODEL_REDESIGN_001.md
SHA-256 8fd53db3423808e22739ab31a6d8c830e8ee57c9771a939ddca3e0d7e27c6f02

/home/dlgus0630/Downloads/A_TO_B_V06_LOCALIZATION_DIAGNOSTIC_001.md
SHA-256 6ec0cb380eaffc98798f15dd053fcf4f374073e53115fa42f0cae3810c19d122
```

### 우선순위 변경의 핵심

이전 내부 계획의 “독립 Validation을 더 촬영한다”는 단계는 폐기한다. 독립 Validation은
이미 촬영·동결됐고, 최종서 §0.8과 §13에 따라 다음을 하지 않는다.

```text
재촬영 금지
Epoch 증가 금지
Loss/후보 탐색 금지
외부 Test 540 사용 금지
결과를 본 뒤 Split/HSV/dilation 변경 금지
```

오늘의 목표는 억지 PASS가 아니라 **재현 가능한 PASS 또는 중단 판정 1개**다.

## 2. 절대 보존할 계약

- A NPU RTL / AXI / Register Map 변경 0
- C Event / Control / Servo / Laser RTL 변경 0
- Input `64x64x2 signed INT8`
- NPZ HWC → NPU CHW
- Channel 0=Positive, 1=Negative
- x1 CNN `2→8→16→32→1`, Bias 없음
- 8x8 Heatmap, YX Raster `FIRST_MAX`
- 좌표 `x=cell_x*8+4`, `y=cell_y*8+4`
- OIHW signed INT8 Weight, A RTL bit-exact Q24 Requant
- `model_v03` 정본 덮어쓰기 금지
- 레이저 촬영/Label/Calibration 완전 제외
- Color 중심을 Label/NPU 출력/Servo 좌표로 복사 금지

x2/x4는 진단 Probe다. A 승인 없이 `DEMO_ONLY`, `model_v04`, `FINAL`, INT8 Weight로
납품하지 않는다.

## 3. 동결 Dataset — 이 다섯 Session 외 접근 금지

Selection:

```text
ai/demo_blue_01_selected_sessions.json
```

Train:

```text
demo_blue_01_target_train_004           target, 1800 raw / 1739 NPZ
demo_blue_01_target_train_supp_002      target, 1200 raw / 1154 NPZ
demo_blue_01_notarget_train_004         no-target, 600 raw / 599 NPZ
```

Validation:

```text
demo_blue_01_target_validation_002      target, 1200 raw / 1128 NPZ
demo_blue_01_notarget_validation_006    no-target, 600 raw / 599 NPZ
```

현재 Raw/Dataset에는 위 다섯 DEMO Session만 남아 있다. 새 Session을 만들지 않는다.

동결 파일:

```text
results/v06_same_day/dataset_manifest.json
SHA-256 519f254ad1117b845ecce62accabc0f2d05897f9cceac45ef6fcef4c45f2b895

results/v06_same_day/frozen_split.json
SHA-256 85881a95914736f777c6f0f892d9749fcf7fb0c29422b2d87e7139e23c4b2bec
```

동결 수치:

```text
Session                       5
Raw PNG                       5400
NPZ                           5219
Target NPZ                    4021
No-target NPZ                 1198
Target Train / Validation     2893 / 1128
No-target Train / Validation  599 / 599
Train/Validation Session 중복 0
Frame SHA 중복                0
Previous/Current Color        보존
External Test                 0
```

Color Gate Validation은 이미 PASS다.

```text
results/demo_blue_01/color_gate_validation.json
TP/FN/FP/TN = 1195/5/0/600
TPR         = 99.5833%
FPR         = 0%
Precision   = 100%
HSV         = H 88..118, S>=120, V>=100
Area        = 250..12000
```

## 4. 기존 결과 상태 — 재학습하지 말 것

### BASE-X1-FULL

```text
Checkpoint  weights/demo_blue_01/d0_v03_exact.pt
SHA-256     feb72b82c93b3c4eb1a80c3707fe0a922698d2b6be5ae39435f0d0263c1565e2
Metrics     results/v06_same_day/base_x1_full_metrics.json
Train Acc   70.6187%
Val Acc     62.5887%
median/p95  0 / 32 px
Score AUC   0.727496
판정        FAIL
```

### BASE-X1-QF

```text
Metrics       results/v06_same_day/base_x1_quality_filtered_metrics.json
Criterion     positive_argmax_distance == 0
사전 고정     false (결과 후 사후 정의)
전체/통과/탈락 4021 / 1101 / 2920
Train/Val Acc 78.3270% / 77.5641%
Val p95       24 px
판정          진단용, 최종 PASS 선택 사용 금지
```

### D1 QAT

최종서 도착 전에 이미 끝났다. 재시작하지 않고 이력만 보존한다.

```text
weights/demo_blue_01/d1_d0_exact_qat.pt
results/demo_blue_01/d1_d0_exact_qat_history.json
Best epoch FP32 Validation Cell Acc = 67.1099%
```

최종서 §0.1/§6.2에 따라 E2 후보로 사용하지 않으며 추가 QAT 근거로도 쓰지 않는다.

## 5. STEP 0/1에서 아직 만들어야 할 파일

이미 존재:

```text
results/v06_same_day/dataset_manifest.json
results/v06_same_day/frozen_split.json
results/v06_same_day/base_x1_full_metrics.json
results/v06_same_day/base_x1_quality_filtered_metrics.json
```

아직 누락:

```text
results/v06_same_day/preflight_report.md
results/v06_same_day/base_x1_history.json
results/v06_same_day/base_x1_checkpoint.sha256
```

`base_x1_history.json`은 기존
`results/demo_blue_01/d0_v03_exact_history.json`의 내용과 SHA를 보존해 생성한다. 숫자를
재계산해 바꾸지 않는다. Sidecar에는 위 D0 checkpoint SHA를 정확히 쓴다.

`preflight_report.md` 필수 항목:

```text
Train/Validation Frame 및 Session 실측
Session 중복 0
Frame SHA 중복 0
외부 Test 사용 0
Previous/Current Color 보존 YES
Current Label = Current Frame 파란 Marker 중심
Event 생성 코드/설정
HSV Color Gate 코드/설정
dataset/split SHA
```

## 6. E1 x2 Capacity Probe — 현재 증거와 빈칸

기존 진단:

```text
results/demo_blue_01/capacity_probe.json
SHA-256 2a3e598937d1cde5839de3e49522b5f93378494574a8afe5a7e9e129cd0679cf
x1 train/val 93.4324% / 46.1879%
x2 train/val 99.6889% / 43.2624%
x4 train/val 100.0000% / 42.7305%
External Test 0
```

x2는 Validation `<90%`이므로 E1 의미상 FAIL이며, E2도 실패하면 최종 분기는
`FAIL-INPUT-LABEL`이다. 그러나 현재 저장소 전체에서 x2 checkpoint를 찾지 못했다.
따라서 다음 필수 산출물은 아직 없다.

```text
results/v06_same_day/e1_x2_validation_metrics.json
results/v06_same_day/e1_x2_per_frame.csv
results/v06_same_day/e1_x2_error_histogram.json
results/v06_same_day/e1_x2_checkpoint.sha256
```

최종서 §5는 **checkpoint가 있으면** 재학습 없이 평가하라고 했다. 없는 checkpoint를 만들기
위해 x2를 재학습하지 않는다. 위 네 파일에는 기존 `capacity_probe.json`의 실측과
`checkpoint_not_found=true`, 재현 한계를 정직하게 기록한다. checkpoint SHA를 지어내지
않는다. A에게 근거 공백으로 명시한다.

## 7. E2 Color-Masked Event — 완료된 부분

코드/Config:

```text
ai/color_masked_event.py
SHA-256 846cf0c6a6f22721d1a6b821d590be6b32d0755c3e5de59cb55b536284d36825

configs/color_masked_event_v01.json
SHA-256 379a19068efc7e70db3d6f781006a7c526cda94af55e74b9188b5ffa510c51eb
```

고정 Config:

```text
Mask source      Current Color Frame + 촬영 시점 Color Gate
HSV              H 88..118, S>=120, V>=100
Blob area        250..12000
Resize           INTER_AREA -> >0
Dilation         64x64 좌표 반경 4, ellipse 9x9, 1회
반경 근거         frozen split motion speed p99=4 px, E2 결과 전 고정
Ground Truth     Mask 생성 사용 0
Channel/Shape    불변
```

Masked Dataset 생성 완료:

```text
ai/v06_masked_private/<동결 5 Session>
results/v06_same_day/e2_mask_build_report.json
SHA-256 f1d6aa87f88428ba4b074a29972b65acbda75c842c35a361fa81d54b67d96adb
```

Build 결과:

```text
5219/5219 Sample 생성
Target empty mask 0
Target empty masked tensor 0
No-target 1198 Sample은 mask/tensor 모두 0 (설계대로)
External Test 0
```

검사 완료:

```text
python -m py_compile ai/color_masked_event.py PASS
Target/No-target 대표 NPZ shape=(64,64,2), dtype=int8 PASS
기존 Metadata key 보존 PASS
Mask 밖 0, 남은 값 원본과 동일 PASS
No-target masked tensor 0 PASS
```

아직 없는 E2 산출물:

```text
results/v06_same_day/e2_mask_config.json
results/v06_same_day/e2_mask_x1_history.json
results/v06_same_day/e2_mask_x1_fp32_metrics.json
results/v06_same_day/e2_mask_x1_per_frame.csv
results/v06_same_day/e2_mask_x1_error_histogram.json
results/v06_same_day/e2_mask_x1_checkpoint.pt
```

`e2_mask_config.json`은 고정 Config를 복사/참조하되 새 값을 고르지 않는다.

## 8. 다음 AI가 실제로 실행할 순서

### 8.1 먼저 증거 파일 보완

1. §5의 `preflight_report.md`, base history, checkpoint SHA 생성
2. §6의 E1 결과 파일을 기존 측정에서 생성하되 checkpoint 부재를 명시
3. `e2_mask_config.json`에 frozen Config/SHA를 고정
4. 모든 파일에 `external_test_used=false` 기록

### 8.2 E2 x1 FP32를 정확히 1회 학습

시작점은 D0 checkpoint가 아니라 정본 v03이다.

```bash
PYTHONPATH=ai ./.venv/bin/python ai/train.py \
  --dataset-dir ai/v06_masked_private/demo_blue_01_target_train_004 \
  --additional-dataset-dir ai/v06_masked_private/demo_blue_01_target_train_supp_002 \
  --additional-dataset-dir ai/v06_masked_private/demo_blue_01_target_validation_002 \
  --no-target-dir ai/v06_masked_private/demo_blue_01_notarget_train_004 \
  --additional-no-target-dir ai/v06_masked_private/demo_blue_01_notarget_validation_006 \
  --init-checkpoint weights/tiny_cnn_fp32_model_v03.pt \
  --loss hybrid \
  --localization-weight 8 \
  --score-weight 1 \
  --positive-margin 1 \
  --negative-margin 0.5 \
  --selection-mode v06_pareto \
  --selection-auc-weight 0 \
  --learning-rate 0.0002 \
  --epochs 200 \
  --patience 200 \
  --seed 42 \
  --split-strategy session \
  --samples-per-cell 0 \
  --min-active-pixels 1 \
  --max-active-pixels 8192 \
  --min-target-positive-pixels 0 \
  --min-target-event-pixels 0 \
  --min-target-event-ratio 0 \
  --min-train-target-event-ratio 0 \
  --no-require-target-positive-argmax \
  --argmax-diagnostic-only \
  --balance-train-classes \
  --no-evaluate-test \
  --no-freeze-backbone \
  --augment-train-d4 \
  --output-model results/v06_same_day/e2_mask_x1_checkpoint.pt \
  --pareto-output-dir results/v06_same_day/e2_mask_x1_pareto \
  --split-manifest results/v06_same_day/e2_mask_x1_split.json \
  --history-output results/v06_same_day/e2_mask_x1_history.json \
  --report-output results/v06_same_day/e2_mask_x1_report.md
```

이 명령 전후 `frozen_split.json`과 생성된 E2 split의 Session/파일 basename 집합이 같은지
검사한다. Path root가 `v06_dataset_private`→`v06_masked_private`로 바뀌는 것 외에
membership가 달라지면 결과를 사용하지 않는다.

학습이 끝나기 전에 후보를 추가하거나 Epoch/Loss/Mask를 바꾸지 않는다.

### 8.3 E2 FP32 Gate 평가

학습 History의 단일 `cell_accuracy`만으로 판정하지 않는다. 별도 evaluator를 만들거나
기존 진단 평가 로직을 재사용해 다음 파일을 모두 생성한다.

```text
results/v06_same_day/e2_mask_x1_fp32_metrics.json
results/v06_same_day/e2_mask_x1_per_frame.csv
results/v06_same_day/e2_mask_x1_error_histogram.json
```

FP32 Gate:

```text
Validation Session 중복        0
Cell Accuracy                  >=90%
pixel error median             <=4 px
pixel error p95                <=8 px
Validation 표본 0개 Cell       0
Color Gate TPR                 >=95%
Color Gate FPR                 <=1%
```

모두 PASS가 아니면 **INT8/PTQ/QAT 실행 금지**다.

### 8.4 FP32 FAIL일 때 즉시 종료

E1 x2 Validation도 43.2624%로 실패했으므로 E2 FP32가 하나라도 미달이면:

```text
최종 판정 = FAIL-INPUT-LABEL
```

재촬영, 재학습, QAT, 외부 Test를 하지 않는다. STEP 10 FAIL 전달물과 회신서를 만든다.

### 8.5 FP32 PASS일 때만 INT8

1. 기존 A RTL 동일 PTQ로 INT8 평가
2. 다음 전부 PASS면 QAT 없이 `DEMO-MASKED-PASS`

```text
INT8 Val Cell Accuracy >=90%
INT8 median <=4 px
INT8 p95 <=8 px
FP32→INT8 drop <=2 pp
FP32/INT8 Agreement >=97%
Layer별 RTL 동일 Integer Golden PASS
```

3. FP32 PASS인데 PTQ만 미달일 때만 `E2_MASK_X1_QAT` 1회 허용
4. QAT 후 미달이면 `FAIL-INT8`; 다른 QAT 금지

## 9. 최종 판정표 — 한 개만 선택

```text
E2 FP32+INT8 PASS              DEMO-MASKED-PASS
E2 FP32 PASS, PTQ/QAT FAIL     FAIL-INT8
E2 FP32 FAIL, E1 x2 PASS       NEED-STRUCTURE-CR
E2 FP32 FAIL, E1 x2 FAIL       FAIL-INPUT-LABEL
E2 Color 원본 없음             BLOCKED-NO-COLOR-SOURCE
```

현재 Color 원본은 있으므로 마지막 분기는 해당하지 않는다. 현재 E1 실측은 FAIL이다.

## 10. 최종서가 요구하는 파일명

공통/FAIL:

```text
handoff/B_TO_A_V06_SAME_DAY_DECISION_001.md
results/v06_same_day/dataset_manifest.json
results/v06_same_day/frozen_split.json
results/v06_same_day/base_x1_full_metrics.json
results/v06_same_day/base_x1_quality_filtered_metrics.json
results/v06_same_day/e1_x2_validation_metrics.json
results/v06_same_day/e2_mask_config.json
results/v06_same_day/e2_mask_x1_fp32_metrics.json
results/v06_same_day/decision_matrix.json
results/v06_same_day/manifest.sha256
```

PASS일 때만 추가:

```text
weights/tiny_cnn_fp32_model_v04_demo_masked_x1.pt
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
results/v06_same_day/e2_mask_x1_int8_metrics.json
b_deliver_v04_demo_masked_x1.zip
b_deliver_v04_demo_masked_x1.zip.sha256
```

`weights/scales.json`에는 다음 의미가 반드시 들어간다.

```json
{
  "model_version": "model_v04_demo_masked_x1",
  "profile_id": "DEMO_BLUE_01",
  "demo_only": true,
  "input_preprocess": "color_masked_event_v01",
  "external_test_used_for_selection": false
}
```

PASS가 아니면 Weight/Golden/Test Vector/ZIP을 만들지 않는다.

## 11. 회신서 필수 표현

최종 회신은 A 문서 §11 양식을 그대로 사용한다. 선택지는 하나만 체크한다.

```text
DEMO-MASKED-PASS / FAIL-INT8 / NEED-STRUCTURE-CR /
FAIL-INPUT-LABEL / BLOCKED-NO-COLOR-SOURCE
```

허용 표현:

```text
PS Color Gate가 표적 영역을 제한하고 FPGA INT8 NPU가 그 Event Tensor의 위치를 추론했다.
```

금지 표현:

```text
FPGA NPU 단독으로 파란 물체를 인식했다.
C Event Adapter 실물 경로를 완전히 통과했다.
Color Detector 중심을 NPU가 추론했다.
```

최종 판정 후 A 회신 전까지 재촬영·추가 후보·외부 Test를 실행하지 않는다.

## 12. Git/작업 트리

현재 HEAD는 범용 V06 진단 Commit까지이며 당일 최종 작업은 모두 미커밋이다.

주요 신규/변경:

```text
?? ai/color_masked_event.py
?? configs/color_masked_event_v01.json
?? ai/v06_masked_private/               # private, 전달 ZIP 금지
?? results/v06_same_day/
?? handoff/INTERNAL_NEXT_AI_V06_DEMO_BLUE_01_001.md
M  ai/DEMO_BLUE_01_CAPTURE_GUIDE.md
M  ai/collect_v06_session.py
```

다음 V05 변경은 별도 기존 변경이므로 당일 E2 Commit에 섞거나 되돌리지 않는다.

```text
M ai/compare_v05_relaxed_d1_ablation.py
M ai/run_v05_relaxed_d1_ablation.py
M handoff/B_TO_A_V05_RELAXED_D1_COVER_001.md
M handoff/B_TO_A_V05_RELAXED_D1_RESULT_001.md
```

Commit 전 `git diff`로 분리하고, private Color/Dataset은 Git/ZIP에 넣지 않는다. 최종
Commit hash를 회신서와 Manifest에 기록한다. Push는 사용자가 요청하기 전까지 하지 않는다.

## 13. 다음 AI의 첫 사용자 보고

```text
최종서 기준으로 재촬영은 중단됐습니다. Dataset/Split 동결과 E2 Masked Dataset 생성까지
완료됐고, 현재 실행 중인 학습 프로세스는 없습니다. 먼저 누락된 preflight/E1 근거 파일을
고정한 뒤 E2 x1 FP32를 허용된 1회만 학습하겠습니다. FP32가 90%/p95 8px Gate를 넘지
못하면 INT8·QAT·외부 Test 없이 FAIL-INPUT-LABEL 판정서로 종료하겠습니다.
```

