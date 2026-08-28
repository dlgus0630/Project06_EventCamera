# FP32 Tiny CNN Accuracy Report

## 규격

- Base Spec: `common_v1.5`
- Model Version: `model_v04`
- Dataset: `ai/dataset_samples_target_v03_strict`
- Input: `64×64×2`, signed INT8 저장, 실제값 `0~127`
- FP32 입력 변환: `input_int8 / 127.0`
- CNN: `2→8→16→32→1`, Conv1~3 `3×3/s2/p1`, Conv4 `1×1/s1/p0`
- Bias: 없음
- Conv1~3: ReLU
- Conv4: ReLU 없음
- Argmax: Raster FIRST_MAX
- Loss: `HybridDetectionLoss(localization_weight=8, score_weight=4, positive_margin=1, negative_margin=0.5, label_smoothing=0)`
- Initialization: `weights/v04_candidates/candidate_b.pt`
- Trainable Range: `Conv1~4`
- Learning Rate: `2e-05`
- Train D4 Augmentation: `True`
- Train Polarity Swap Augmentation: `False`
- Train Synthetic Target Samples/Epoch: `0`
- Synthetic Donor Target Event Ratio Minimum: `0.1`
- Synthetic Target Patch: `16×16`
- Train Target/Active Event Ratio Minimum: `0`

## Dataset

- 품질 사용 Sample: 3200
- 품질 제외 Sample: 0
- Target Cell Positive Event 최소: 4 pixel
- Target Cell 전체 Event 최소: 8 pixel
- Target/Active Event 비율 최소: 0.1
- Target Cell Positive Energy Argmax 필수: False
- Split 전략: `session` (촬영 Session 역할 고정(누수 방지))
- Train: 2432
- Validation: 512
- Test: 256
- Test Evaluation Enabled: False
- Test-blind 제외 표적/무표적 Sample: 256 / 100
- 무표적 Dataset: `ai/no_target_samples_v03`
- 무표적 Train / Validation / Test: 1210 / 370 / 100

## 실측 결과

- Best Epoch: 287
- Validation Cell Accuracy: 0.777344
- Validation Target Mean MAE: 2.562500 px
- Test Evaluation: `NOT_EVALUATED` (`--no-evaluate-test`)
- Test Cell Accuracy: `NOT_EVALUATED`
- Test Target X/Y/Mean MAE: `NOT_EVALUATED`

## SCORE_TH 분리도 (FP32 Heatmap max logit)

- Validation Positive Max Score 평균: 3.727052
- Validation Negative Max Score 평균: 2.210395
- Validation Score Margin: 1.516657
- Validation Score AUC: 0.758396
- Test Positive/Negative Max Score 평균: `NOT_EVALUATED`
- Test Score Margin/AUC: `NOT_EVALUATED`
- Test `score > 0` TPR/FPR: `NOT_EVALUATED`

## 후속 정수 경로 측정

- `SCORE_TH`: 이 보고서는 FP32 학습 단계 결과다. 최종 RTL INT8 실측은
  `results/model_v04_score_th_calibration_report.md`를 기준으로 한다
- CPU FP32 Latency: 별도 Baseline 측정 전까지 TBD
- INT8 Accuracy: `results/model_v04_int8_accuracy.json`에서 별도 기록한다
