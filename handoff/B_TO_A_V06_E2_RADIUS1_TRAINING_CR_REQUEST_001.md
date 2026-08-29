# B → A V06 E2 Radius-1 Recovery 학습 CR 요청 #001

## 판정과 승인 범위

- E3 `E3_BOUNDARY_X1_FP32`는 Validation exact Cell Accuracy `77.5709%`로 실패했다.
- E2 `E2_MASK_X1_FP32`를 현재 기준선으로 복귀한다.
- 승인 대상은 `E4_E2_RADIUS1_X1_FP32` 후보 단 1개다.
- 사용자가 2026-08-29 본 작업에서 "원인분석하고 확실해지면 일단 실제로 한번 만들어봐"라고 직접 실행을 승인했다.
- 추가 FP32 후보, 외부 Test, PTQ, QAT은 본 승인에 포함하지 않는다.

## 원인 진단

E3의 유일한 학습 변경인 `distance_aware_neighbor_weight=0.25`는 내부 Cell에서
exact Cell target 확률을 `1/3`, 인접 8 Cell의 합을 `2/3`로 정규화한다. 이는
exact argmax Gate와 반대 방향으로 최적화 압력을 분산시켰다.

| 비교 | Sample 수 |
|---|---:|
| E2/E3 모두 정답 | 844 |
| E2 정답 → E3 오답 | 166 |
| E2 오답 → E3 정답 | 31 |
| 둘 다 오답 | 87 |

E2의 오답 118개 중 101개(`85.6%`)가 원본 좌표상 exact Cell 경계 7 px 이내에
몰렸다. E2 checkpoint를 그대로 두고 Color Mask dilation만 진단한 결과는
다음과 같다.

| Split | Radius 4 | Radius 1 | 변화 |
|---|---:|---:|---:|
| Train exact | 2530/2893 (87.4525%) | 2668/2893 (92.2226%) | +4.7701 pp |
| Validation exact | 1010/1128 (89.5390%) | 1018/1128 (90.2482%) | +0.7092 pp |

따라서 E2의 마지막 실패 원인은 x1 용량 부족보다 radius 4 Mask가 현재
Marker 주변의 인접 Cell Event를 과도하게 남긴 영향이 크다. 외부 Test는 사용하지
않았다.

## 단일 후보 고정

| 항목 | E2 | E4 승인 후보 |
|---|---|---|
| CNN | x1 TinyCNN | 동일 |
| Init | `tiny_cnn_fp32_model_v03.pt` | 동일 |
| Label/Loss | exact one-hot / Hybrid | 동일 |
| Seed / Epoch / LR | 42 / 200 / 0.0002 | 동일 |
| Split / D4 | frozen session / enabled | 동일 |
| Color Gate | `88..118`, S/V/area 동결 | 동일 |
| Mask dilation | radius 4 | **radius 1** |
| Target active-pixel filter | `>=1` | `>=0` (radius 1에서 0이 된 3 Sample을 버리지 않고 frozen split 4021개 보존) |

`min-active-pixels=0`은 추가 후보 탐색 변수가 아니라 전처리 반경 축소로 Event가 0이 된
Train 1개·Validation 2개를 사후 제외하지 않기 위한 split 보존 장치다. 이 Sample도
exact Gate의 분모 1128에 그대로 포함한다.

Config는 `configs/color_masked_event_v02_radius1.json` SHA-256
`f6533bc7a8fe97e915ddd8dab7ff397086501a248eb142728c708ab222e47036`으로 학습 전 고정했다.

## Gate

- Validation exact Cell Accuracy `>=90%` (`>=1016/1128`)
- median `<=4 px`, p95 `<=8 px`
- 64 Cell 전체에 Validation Sample `>=1`
- Train/Validation Session 중복 `0`
- Color Gate TPR `>=95%`, FPR `<=1%`
- 외부 Test access `0`

FP32 Gate의 한 항목이라도 실패하면 후보를 FAIL로 고정하고 PTQ/QAT을 실행하지
않는다. Gate를 통과해도 INT8 진행은 별도 승인 대상이다.
