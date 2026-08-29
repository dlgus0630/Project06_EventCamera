# FP32 Tiny CNN Accuracy Report

## 규격

- Base Spec: `common_v1.5`
- Model Version: `model_v04`
- Dataset: `/home/dlgus0630/workspace/AI/Project06_EventCamera/ai/v06_dataset_private/v06_tp_cell_5_7_supp_train_002`
- Input: `64×64×2`, signed INT8 저장, 실제값 `0~127`
- FP32 입력 변환: `input_int8 / 127.0`
- CNN: `2→8→16→32→1`, Conv1~3 `3×3/s2/p1`, Conv4 `1×1/s1/p0`
- Bias: 없음
- Conv1~3: ReLU
- Conv4: ReLU 없음
- Argmax: Raster FIRST_MAX
- Loss: `HybridDetectionLoss(localization_weight=8, score_weight=1, positive_margin=1, negative_margin=0.5, label_smoothing=0, distance_aware_neighbor_weight=0)`
- Initialization: `weights/v06_candidates/r1_v03_exact.pt`
- Trainable Range: `Conv1~4`
- Learning Rate: `5e-05`
- Train D4 Augmentation: `True`
- Train Polarity Swap Augmentation: `False`
- Train Synthetic Target Samples/Epoch: `0`
- Synthetic Donor Target Event Ratio Minimum: `0.1`
- Synthetic Target Patch: `16×16`
- Train Target/Active Event Ratio Minimum: `0`

## Dataset

- 품질 사용 Sample: 2917
- 품질 제외 Sample: 0
- Target Cell Positive Event 최소: 0 pixel
- Target Cell 전체 Event 최소: 0 pixel
- Target/Active Event 비율 최소: 0
- Target Cell Positive Energy Argmax 필수: False
- Split 전략: `session` (촬영 Session 역할 고정(누수 방지))
- Train: 1609
- Validation: 1308
- Test: 0
- Test Evaluation Enabled: False
- Test-blind 제외 표적/무표적 Sample: 0 / 0
- 무표적 Dataset: `/home/dlgus0630/workspace/AI/Project06_EventCamera/ai/v06_dataset_private/v06_nt_n1_train`
- 무표적 Train / Validation / Test: 897 / 897 / 0

## 실측 결과

- Best Epoch: 198
- Validation Cell Accuracy: 0.649083
- Validation Target Mean MAE: 4.715596 px
- Test Evaluation: `NOT_EVALUATED` (`--no-evaluate-test`)
- Test Cell Accuracy: `NOT_EVALUATED`
- Test Target X/Y/Mean MAE: `NOT_EVALUATED`

## SCORE_TH 분리도 (FP32 Heatmap max logit)

- Validation Positive Max Score 평균: 6.669901
- Validation Negative Max Score 평균: 6.086690
- Validation Score Margin: 0.583211
- Validation Score AUC: 0.569297
- Test Positive/Negative Max Score 평균: `NOT_EVALUATED`
- Test Score Margin/AUC: `NOT_EVALUATED`
- Test `score > 0` TPR/FPR: `NOT_EVALUATED`

## 후속 정수 경로 측정

- `SCORE_TH`: 이 보고서는 FP32 학습 단계 결과다. 최종 RTL INT8 실측은
  `results/model_v04_score_th_calibration_report.md`를 기준으로 한다
- CPU FP32 Latency: 별도 Baseline 측정 전까지 TBD
- INT8 Accuracy: `results/model_v04_int8_accuracy.json`에서 별도 기록한다
