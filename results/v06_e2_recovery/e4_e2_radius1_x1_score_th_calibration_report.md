# SCORE_TH INT8 Calibration Report

## 입력과 판정 경로

- Checkpoint: `results/v06_e2_recovery/e4_e2_radius1_x1_checkpoint.pt`
- Target Dataset: `ai/v06_masked_radius1_private/demo_blue_01_target_train_004`
- No-target Dataset: `ai/v06_masked_radius1_private/demo_blue_01_notarget_train_004`
- Evaluation Scope: **held-out `validation` only**
- Quantization Calibration: target `target_plus_motion_negative` split (3492 Sample)
- Score Domain: **signed INT8 Conv4 output — 전달물 Integer Golden/RTL과 동일 경로**
- Valid 식: `target_valid = (heatmap_max_score > SCORE_TH)`

## 실측 분포

| 구분 | Sample | Min | Median | P90 | P95 | P99 | Max |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 표적 있음 | 1128 | 0 | 21.0 | 45.0 | 54.0 | 70.7 | 85 |
| 표적 없음 | 599 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0 |

- AUC: `0.9991` (`0.5`는 무작위 수준)
- No-target p99 후보 임계값: `0`
- `SCORE_TH=0`: TPR `0.9982`, FPR `0.0000`
- `SCORE_TH=0`: TPR `0.9982`, FPR `0.0000`
- Youden 진단 후보 `0`: TPR `0.9982`, FPR `0.0000`
- Validation 고정값 `0`: TPR `0.9982`, FPR `0.0000` (`MIN_FPR_SUBJECT_TO_TPR_GE_0.95`)

## 전체 수집분 진단

학습에 사용한 Sample까지 포함한 값은 임계값 선택 근거로 사용하지 않고 분포 이동 확인용으로만 기록한다.

- 품질 통과 표적 / 전체 무표적: 5301 / 2428 Sample
- AUC: `0.6093`
- 표적/무표적 Score 중앙값: `25.0` / `3.5`

## 판정

외부 Test를 보지 않은 Validation에서 위 `selected_validation` SCORE_TH를 고정한다.
이후 strict Test와 V04 외부 540개 평가에서는 이 값을 변경하지 않는다.
