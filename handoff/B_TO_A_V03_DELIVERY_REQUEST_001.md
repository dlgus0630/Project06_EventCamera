# B → A v03 통합 후보 전달 및 회귀 요청 #001

| 항목 | 내용 |
| --- | --- |
| 문서 ID | `B_TO_A_V03_DELIVERY_REQUEST_001` |
| 발신 | B (CNN / Quantization / Integer Golden Model) |
| 수신 | A (NPU RTL / SoC / 통합) |
| 기준 | `common_v1.5`, A의 v02 진행 승인 및 §13 Version Lock |
| 상태 | **A v03 통합 완료 — 18/18 PASS, 잔여 요청 회신 완료** |

> **2026-08-27 상태 갱신:** A의 `A_TO_B_V03_REQUEST_001`에서 RTL 회귀
> 3 case × 6 TB = 18/18 PASS와 v03 통합 완료를 확인했다. 잔여 요청은
> `B_TO_A_V03_RESPONSE_001.md`로 회신한다.

## 1. 전달물

```text
results/b_deliver_v03.zip
sha256 = 2a73ff6a810cd8b44b599440ee85cefbd9e6028dc528a9f364f4af9887c75b90
files  = 25
```

```text
MODEL       = model_v03
WEIGHT      = weight_v03
GOLDEN      = golden_v03
TEST_VECTOR = testvec_v03
```

네 Version은 부분 교체하지 않는다. A 회귀 PASS가 확인됐으므로 현재 통합 정본은
`model_v03 / weight_v03 / golden_v03 / testvec_v03` 묶음이다.

## 2. v02 대비 변경

- 강화 Gate를 모두 통과한 실제 표적 1,664개를 사용했다. Split은 독립 촬영 Session 기준
  Train/Validation/Test `1,152/256/256`이며 Train 3회, Validation 1회, Test 1회다.
- 실제 무표적 450개는 독립 Session 기준 `250/100/100`으로 분리했다.
- 표적 Gate는 활성 픽셀 `8~1200`, Target Positive Pixel `>=4`, Target Event Pixel
  `>=8`, Target/Active Event Ratio `>=0.10`, Positive Energy Argmax와 Label Cell 일치다.
- 1단계는 전체 Conv를 D4 증강·위치 중심 Loss로 학습했고, 2단계는 선택된 checkpoint에서
  score weight `0.01`로 짧게 보강했다. 색 반전/Polarity Swap은 사용하지 않았다.
- 후보 학습과 선택 중 Test split을 읽지 않았고, Validation FP32/INT8로 최종 후보를 고른
  뒤 Test 256개를 한 번만 평가했다.
- CNN 구조, 입력/출력 Shape, OIHW, bias 없음, SHIFT=24, Rounding/Clamp, Argmax,
  좌표 Mapping 및 `score > SCORE_TH` 인터페이스는 변경하지 않았다.

## 3. B 자체 실측

| 항목 | FP32 | INT8 |
| --- | ---: | ---: |
| held-out Validation Cell Accuracy (256) | 99.22% | 97.66% |
| 최종 held-out Test Cell Accuracy (256) | **98.44%** | **97.66%** |
| 최종 held-out Test Target Mean MAE | 0.219 px | 0.359 px |

- 이전 보류본 INT8 Test Accuracy `55.47%` 대비 최종본은 `97.66%`로
  `+42.19 percentage points`다. 다만 강화 Gate로 모집단이 달라 절대 비교에는 제한이 있다.
- CPU FP32 eager latency: median `0.302 ms`, p90 `0.375 ms` (100회).
- Python/Numpy INT8 Golden reference latency: median `0.690 ms`, p90 `0.771 ms`
  (최적화 NPU kernel 성능이 아님).
- checkpoint → OIHW INT8 Weight/Q24 Multiplier 독립 재계산 PASS.
- case00~02 Conv1~4 Integer Golden bit-exact PASS.
- ZIP 25개 파일, Manifest checksum, 압축 무결성 PASS.
- Case 결과: case00 `(36,28), score=8`, case01 `(4,4), score=126`,
  case02 `score=0`. 괄호는 `(target_x,target_y)`다.

## 4. SCORE_TH와 알려진 제한

Held-out Validation의 INT8 max-score AUC는 `0.2972`다. 현재 CNN 입력은 파란색 자체가
아니라 2채널 grayscale event이므로, 위치 정확도가 높아도 max score 하나만으로 표적과
손·배경 움직임을 안정적으로 분리하지 못했다. 기본 `SCORE_TH=0`에서는 TPR `1.0000`,
FPR `0.8000`이며, 유효한 단일 threshold 후보를 찾지 못했다.

따라서 공통 규격 기본값 `SCORE_TH=0`을 유지하되, 이를 무표적 억제 성능 PASS로 해석하지
않는다. Event Count/색 검출 보조 판정이나 입력 계약 변경은 A/C 승인 Change Request가
필요하다. Weight/Golden과 인터페이스는 임의로 변경하지 않았다.

## 5. A 요청 사항과 완료 상태

1. [완료] ZIP SHA-256과 네 Version 확인
2. [완료] `tools/pack_weights.py` 실행 후 case00~02 Layer별 전수 비교
3. [완료] NPU RTL 회귀 3 case × 6 TB = 18/18 PASS
4. [완료/A] v03 통합 완료
5. [회신 완료/B] 무표적 NPZ 전달·AUC 원인 진단·승인서 수치 정정
6. [진행 중/A] PS CPU 보드 실측 및 N프레임·위치 반경 R 시간축 Gate 평가

상세 수치·파일별 checksum·Known Limitation은 ZIP 안의
`handoff/B_MODEL_HANDOFF.md`를 정본으로 사용한다.
