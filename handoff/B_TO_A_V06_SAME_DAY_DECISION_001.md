# B → A V06 당일 최종 판정 회신 #001

## 1. 최종 판정

- [ ] DEMO-MASKED-PASS
- [ ] FAIL-INT8
- [ ] NEED-STRUCTURE-CR
- [x] FAIL-INPUT-LABEL
- [ ] BLOCKED-NO-COLOR-SOURCE
- 선택: `FAIL-INPUT-LABEL`
- 외부 Test 540 사용 건수: `0`
- 판정 근거 JSON: `results/v06_same_day/decision_matrix.json`
- 근거: E2 x1 FP32는 Validation Cell Accuracy `89.5390%`로 `>=90%` Gate 한 항목에 미달했다. 기존 E1 x2 보존 결과도 Validation `43.2624%`로 FAIL이다.
- 후속 통제: E2 FP32 FAIL이므로 INT8/PTQ/QAT는 실행하지 않았다. A의 다음 판정 전까지 재촬영·추가 후보·외부 Test를 실행하지 않는다.

## 2. Dataset 동결

- Dataset Manifest SHA-256: `519f254ad1117b845ecce62accabc0f2d05897f9cceac45ef6fcef4c45f2b895`
- Frozen Split SHA-256: `85881a95914736f777c6f0f892d9749fcf7fb0c29422b2d87e7139e23c4b2bec`
- Train/Validation Session 수: `3 / 2`
- Train/Validation Frame 수: `3,492 / 1,727` (target `2,893 / 1,128`, no-target `599 / 599`)
- Session 중복: `0`
- Frame SHA 중복: `0`
- 원본 Previous/Current Color 보존: `YES`
- Current Label: 파란 Marker의 Current Frame 중심, exact 8x8 one-hot

## 3. 결과표

| 후보 | Train Acc | Val Acc | median px | p95 px | FP32/INT8 Agreement | 판정 |
|---|---:|---:|---:|---:|---:|---|
| BASE-X1-FULL | 70.6187% | 62.5887% | 0 | 32 | N/A | FAIL 기준선 |
| BASE-X1-QF | 78.3270% | 77.5641% | 0 | 24 | N/A | 진단용·사후 선별 |
| E1-CAPACITY-X2 | 99.6889% | 43.2624% | N/A | N/A | N/A | 진단용 FAIL* |
| E2-MASK-X1-FP32 | 87.4525% | 89.5390% | 0 | 8 | N/A | FP32 FAIL (Acc만 미달) |
| E2-MASK-X1-INT8 | N/A | N/A | N/A | N/A | N/A | FP32 FAIL로 미실행 |

\* E1의 보존된 capacity-probe Validation 수치다. x2 checkpoint가 보존되지 않아 per-frame 재평가는 수행하지 않았으며, 금지된 재학습으로 checkpoint를 만들지 않았다. 이 증빙 한계는 `e1_x2_validation_metrics.json`에 명시했다.

E2 FP32 Gate 세부 결과:

| 항목 | 실측 | 기준 | 결과 |
|---|---:|---:|---|
| Validation Session 중복 | 0 | 0 | PASS |
| Validation Cell Accuracy | 89.5390% | >=90% | **FAIL** |
| Validation pixel error p95 | 8px | <=8px | PASS |
| Validation pixel error median | 0px | <=4px | PASS |
| Validation 표본 0개 Cell | 0 | 0 | PASS |
| Color Gate TPR | 99.5833% | >=95% | PASS |
| Color Gate FPR | 0% | <=1% | PASS |

## 4. Color Mask 구현

- 코드 경로: `ai/color_masked_event.py`
- 설정 경로: `configs/color_masked_event_v01.json`
- HSV: `H=88..118`, `S>=120`, `V>=100`, Blob area `250..12000`
- Morphology: 3x3 open 1회, close 1회
- Dilation: 64x64 Tensor 좌표에서 반경 4, ellipse 9x9, 1회
- Resize: Color Blob Mask를 `cv2.INTER_AREA`로 64x64 축소한 뒤 `>0`
- Train/Validation/Runtime 동일 로직 확인: `YES`
- Ground Truth를 Mask 생성에 사용한 건수: `0`
- Mask 후에도 Tensor shape/dtype/channel: `64x64x2 / int8 / Positive,Negative` 유지

## 5. 재현

- Git commit: `d29655bc097d5a7085df8e8b84fa814cfb2d3593`
- Python/package version: Python `3.12.3`, PyTorch `2.13.0+cpu`, NumPy `2.5.2`, OpenCV `5.0.0`
- E2 Checkpoint SHA-256: `849667c5928c1c40a6e1859fc3b4309e7c46b883ffc648ae1f8b60189ab041f2`
- 산출물 Manifest SHA-256: `4b55c7b64b7de952c08ca49362c653f42f655d415708826e2fd53a75cd83a82e`
- Test 평가: `NOT_EVALUATED (--no-evaluate-test)`

학습 명령:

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
  --selection-mode v06_pareto --selection-auc-weight 0 \
  --learning-rate 0.0002 --epochs 200 --patience 200 --seed 42 \
  --split-strategy session --samples-per-cell 0 \
  --min-active-pixels 1 --max-active-pixels 8192 \
  --min-target-positive-pixels 0 --min-target-event-pixels 0 \
  --min-target-event-ratio 0 --min-train-target-event-ratio 0 \
  --no-require-target-positive-argmax --argmax-diagnostic-only \
  --balance-train-classes --no-evaluate-test --no-freeze-backbone \
  --augment-train-d4 \
  --output-model results/v06_same_day/e2_mask_x1_checkpoint.pt \
  --pareto-output-dir results/v06_same_day/e2_mask_x1_pareto \
  --split-manifest results/v06_same_day/e2_mask_x1_split.json \
  --history-output results/v06_same_day/e2_mask_x1_history.json \
  --report-output results/v06_same_day/e2_mask_x1_report.md
```

독립 FP32 평가 명령:

```bash
PYTHONPATH=ai ./.venv/bin/python ai/eval_v06_same_day_fp32.py \
  --checkpoint results/v06_same_day/e2_mask_x1_checkpoint.pt \
  --history results/v06_same_day/e2_mask_x1_history.json \
  --split results/v06_same_day/e2_mask_x1_split.json \
  --frozen-split results/v06_same_day/frozen_split.json \
  --dataset-manifest results/v06_same_day/dataset_manifest.json \
  --color-gate-metrics results/v06_same_day/color_gate_validation.json \
  --metrics-output results/v06_same_day/e2_mask_x1_fp32_metrics.json \
  --per-frame-output results/v06_same_day/e2_mask_x1_per_frame.csv \
  --histogram-output results/v06_same_day/e2_mask_x1_error_histogram.json
```

## 6. A에게 보내는 파일

- `handoff/B_TO_A_V06_SAME_DAY_DECISION_001.md` (본 회신서)
- `results/v06_same_day/dataset_manifest.json` — `519f254ad1117b845ecce62accabc0f2d05897f9cceac45ef6fcef4c45f2b895`
- `results/v06_same_day/frozen_split.json` — `85881a95914736f777c6f0f892d9749fcf7fb0c29422b2d87e7139e23c4b2bec`
- `results/v06_same_day/base_x1_full_metrics.json` — `14f169a89e9af13103a875276b138eac1b192c2be0c953d79545a464cef97cb3`
- `results/v06_same_day/base_x1_quality_filtered_metrics.json` — `e72d5bf0c672be2633239fb4e8480dd236fe46ad0638f88e181494726c95961d`
- `results/v06_same_day/e1_x2_validation_metrics.json` — `7e2a0c7aa27bd0a81d9ac826a71f100c3637e251548969b1a0a07cb378c01bac`
- `results/v06_same_day/e2_mask_config.json` — `379a19068efc7e70db3d6f781006a7c526cda94af55e74b9188b5ffa510c51eb`
- `results/v06_same_day/e2_mask_x1_fp32_metrics.json` — `e9341da059cac6e543d8787710976b8591400fdb38aa5c6d814882d6ab98a6e0`
- `results/v06_same_day/decision_matrix.json` — `488f923bf61173b395991c14b7448d171e581321e2990cb3e540180dad5f3480`
- `results/v06_same_day/manifest.sha256` — `4b55c7b64b7de952c08ca49362c653f42f655d415708826e2fd53a75cd83a82e`

원본 per-frame CSV, histogram, history, E2 FP32 checkpoint와 구현 코드의 SHA-256은 `results/v06_same_day/manifest.sha256`에 함께 기록했다. FAIL 제출이므로 최종 ZIP이나 INT8 Weight/Golden은 생성하지 않았다.
