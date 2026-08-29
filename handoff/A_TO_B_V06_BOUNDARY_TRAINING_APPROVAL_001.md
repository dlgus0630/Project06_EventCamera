# A → B V06 Boundary-aware Training 승인서 #001

| 항목 | 내용 |
|---|---|
| 문서 ID | `A_TO_B_V06_BOUNDARY_TRAINING_APPROVAL_001` |
| 작성일 | 2026-08-29 |
| 발신 | A — NPU RTL / SoC / PS Software / 최종 통합 |
| 수신 | B — Dataset / CNN / Quantization / Golden |
| 요청 문서 | `B_TO_A_V06_BOUNDARY_TRAINING_CR_REQUEST_001.md` |
| B 제출 커밋 | `eefda0774d99d3d948557aaeb10a6525598c61c0` |
| 승인 대상 | `E3_BOUNDARY_X1_FP32` 고정 후보 1개 |
| 승인 상태 | **APPROVED WITH FIXED CONDITIONS** |
| 승인 효력 | 본 문서 수신 후 즉시 실행 가능 |
| 현재 정본 | `model_v03` 유지. E3 결과는 검증 전까지 Candidate |

---

## 0. A 최종 결정

A는 B의 변경 요청을 다음 고정 조건으로 승인한다.

```text
APPROVED

Experiment                  E3_BOUNDARY_X1_FP32
Candidate count             1
Architecture                x1 TinyCNN 2->8->16->32->1
Input                       color_masked_event_v01, 64x64x2 signed INT8
Initialization              model_v03 checkpoint
Seed                        42
Only training change        distance_aware_neighbor_weight 0.0 -> 0.25
Final evaluation            exact Cell Accuracy
External Test 540           access 0
```

본 승인은 Training-only Loss 변경 실험을 시작해도 된다는 뜻이다. 아래 항목은 아직 승인한 것이 아니다.

- E3 성능 PASS
- `model_v04 FINAL` 승격
- 외부 Test 실행
- A 저장소 Weight 교체
- RTL·보드 통합 완료
- 최종 시연 모델 확정

---

## 1. A가 확인한 B 제출물

A는 B 공개 저장소 커밋 `eefda0774d99d3d948557aaeb10a6525598c61c0`과 A 저장소의
`B/` 수신 사본을 대조했다.

| 파일 | SHA-256 | 결과 |
|---|---|---|
| `handoff/B_TO_A_V06_BOUNDARY_TRAINING_CR_REQUEST_001.md` | `fe93e009036fb74d8c4186edd479bfac0f0dbce45d0a7933db322d24284bf99b` | 일치 |
| `handoff/B_TO_A_V06_BOUNDARY_TRAINING_COMMAND_001.txt` | `b2f05e4df898e73e561c274557f3c1b5299a4693d1f1bf396547f0aa6d838e06` | 일치 |
| `results/v06_boundary/preapproval_checklist.json` | `15e349fb1e4f48c859562a4af00f0beedeadfa95a9be1889c929316f7f921758` | 일치 |

사전 확인 결과:

```text
Checklist                        7/7 PASS
approved_to_train                false
training_started                 false
E3 checkpoint                    없음
External Test access             0
Behavior-changing variable       neighbor_weight 0.0 -> 0.25 하나
Final metric                     exact Cell Accuracy 유지
```

`approved_to_train=false`는 A 승인 전 상태로 정상이다. B는 본 승인서를 수신한 후 별도
post-approval 실행 기록에 승인서 SHA와 실행 시작 시간을 남긴다.

---

## 2. 입력·코드·설정 동결

다음 해시가 하나라도 다르면 본 승인은 자동 무효다. B는 실행을 중단하고 A에 다시
요청한다.

| 동결 대상 | SHA-256 |
|---|---|
| Dataset Manifest | `519f254ad1117b845ecce62accabc0f2d05897f9cceac45ef6fcef4c45f2b895` |
| Frozen Split | `85881a95914736f777c6f0f892d9749fcf7fb0c29422b2d87e7139e23c4b2bec` |
| Color Mask Config | `379a19068efc7e70db3d6f781006a7c526cda94af55e74b9188b5ffa510c51eb` |
| `model_v03` Init Checkpoint | `7592abb6ee06a3b41650e8013aefc4f4dcfbb556d1fc3cc66e7e185ab627ff53` |
| `ai/train.py` | `37df9d59c67f4a65b58e61d0b7ced776902075bf276d86e5f9e795200c457ba7` |
| E2 Reference Checkpoint | `849667c5928c1c40a6e1859fc3b4309e7c46b883ffc648ae1f8b60189ab041f2` |
| 실행 예정 명령 | `b2f05e4df898e73e561c274557f3c1b5299a4693d1f1bf396547f0aa6d838e06` |

다음 값도 변경하지 않는다.

```text
Train/Validation Session         3 / 2
Train/Validation Target Frame    2,893 / 1,128
Train/Validation No-target       599 / 599
Session overlap                  0
Frame SHA duplicate              0
Color Mask                       color_masked_event_v01
HSV                              H=88..118, S>=120, V>=100
Blob Area                        250..12000
Dilation                         64x64 radius 4, ellipse 9x9, 1 iteration
```

---

## 3. 승인하는 실행 명령

B는 다음 파일의 원문 명령을 그대로 사용한다.

```text
handoff/B_TO_A_V06_BOUNDARY_TRAINING_COMMAND_001.txt
SHA-256 b2f05e4df898e73e561c274557f3c1b5299a4693d1f1bf396547f0aa6d838e06
```

실행 전 다음을 확인한다.

```text
[ ] 승인서 파일이 있다.
[ ] 승인서 SHA-256을 post-approval 기록에 남겼다.
[ ] 요청 패키지 SHA 3개가 일치한다.
[ ] Dataset/Split/Mask/init/train.py/명령 SHA가 §2와 일치한다.
[ ] 외부 Test 경로를 열지 않았다.
[ ] 이전 E3 checkpoint가 없다.
```

실행 명령을 복사하여 weight·seed·epoch·split·output 경로를 수정하지 않는다. B 머신의
절대경로는 해당 저장소 안에서 상대경로 명령을 실행하는 방식으로 해결한다.

---

## 4. 승인하는 후보 및 변수

승인하는 FP32 후보는 다음 하나다.

```text
Experiment ID                  E3_BOUNDARY_X1_FP32
Candidate count                1
Start checkpoint               model_v03
Seed                           42
Loss                           hybrid
distance_aware_neighbor_weight 0.25
Epoch                          200
Patience                       200
Learning rate                  0.0002
Split                          session frozen split
Test evaluation                disabled
```

출력 namespace:

```text
results/v06_boundary/e3_boundary_x1_*
```

본 승인으로 허용하지 않는 작업:

- `distance_aware_neighbor_weight` 값 sweep
- 두 번째 FP32 추가 Candidate
- Random Init, x2, x4 Candidate
- 재촬영, Dataset 추가·삭제
- HSV·Mask·Dilation 변경
- Epoch·Seed·Learning Rate·Loss 조합 변경
- Validation을 본 후 설정 재조정
- 외부 Test 540 조기 실행
- A/C RTL·Register·Tensor·CNN 형상 변경

---

## 5. FP32 판정 Gate

E3 FP32에서 다음을 모두 만족해야 PASS다.

| 항목 | 정식 Gate |
|---|---:|
| Validation exact Cell Accuracy | `>=90%` |
| Validation pixel error median | `<=4 px` |
| Validation pixel error p95 | `<=8 px` |
| Validation 표본 0개 Cell | `0` |
| Train/Validation Session 중복 | `0` |
| Color Gate TPR | `>=95%` |
| Color Gate FPR | `<=1%` |

`>=92%`는 안정성 목표일 뿐 정식 PASS Gate를 대체하지 않는다. `89.999...%`를 반올림하여 PASS로
표시하지 않고 원본 정답 건수로 판정한다.

반드시 E2 exact baseline과 비교한다.

| 후보 | Train Acc | Validation Acc | median | p95 | `d=0/1/>=2` |
|---|---:|---:|---:|---:|---|
| E2 exact | `87.4525%` | `89.5390%` | `0 px` | `8 px` | `1010/118/0` |
| E3 boundary | B 결과 | B 결과 | B 결과 | B 결과 | B 결과 |

### 5.1 FP32 FAIL 분기

E3 FP32가 위 Gate 중 하나라도 미달이면:

```text
Final decision : FAIL-BOUNDARY-X1
INT8/PTQ/QAT   : 실행 금지
Additional run : 실행 금지
External Test  : 실행 금지
```

B는 실패 근거를 제출하고 A의 다음 판정을 대기한다.

---

## 6. FP32 PASS 후 조건부 INT8 승인

E3 FP32가 §5 Gate를 모두 통과한 경우에만 다음 순서를 승인한다.

```text
1. E3 FP32 best checkpoint 고정
2. 기존 A RTL 동일 PTQ 1회
3. INT8 Validation + Layer별 Integer Golden 평가
4. PTQ만 미달이면 같은 E3 FP32 checkpoint에서 RTL-aware QAT 1회
5. QAT 후 같은 INT8 Gate 재평가
```

INT8 Gate:

| 항목 | 기준 |
|---|---:|
| INT8 Validation exact Cell Accuracy | `>=90%` |
| INT8 pixel error median | `<=4 px` |
| INT8 pixel error p95 | `<=8 px` |
| FP32→INT8 Accuracy 하락 | `<=2 percentage points` |
| FP32/INT8 Cell Agreement | `>=97%` |
| A RTL 동일 Layer별 Integer Golden | PASS |

PTQ가 이미 모든 Gate를 통과하면 QAT를 실행하지 않는다. QAT 후에도 하나라도 미달이면:

```text
Final decision : FAIL-INT8
Additional run : 실행 금지
External Test  : 실행 금지
```

---

## 7. 외부 Test 통제

본 승인서는 외부 Test 540개 실행을 승인하지 않는다.

```text
Train                  금지
Validation             금지
Calibration            금지
Threshold selection    금지
Candidate selection    금지
Final evaluation       별도 A 승인 전까지 금지
```

B는 E3 FP32·INT8 내부 Gate를 모두 통과하더라도 외부 Test를 즉시 열지 않고, 내부 Gate 결과와
전달물을 A에 먼저 제출한다.

---

## 8. B 결과 제출물

B는 실행 후 다음을 제출한다.

```text
handoff/B_TO_A_V06_BOUNDARY_TRAINING_RESULT_001.md
results/v06_boundary/postapproval_execution_record.json
results/v06_boundary/e3_boundary_x1_history.json
results/v06_boundary/e3_boundary_x1_split.json
results/v06_boundary/e3_boundary_x1_fp32_metrics.json
results/v06_boundary/e3_boundary_x1_per_frame.csv
results/v06_boundary/e3_boundary_x1_error_histogram.json
results/v06_boundary/manifest.sha256
```

FP32 PASS 후 INT8까지 통과한 경우 추가:

```text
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
results/v06_boundary/e3_boundary_x1_int8_metrics.json
b_deliver_v04_demo_masked_boundary_x1.zip
b_deliver_v04_demo_masked_boundary_x1.zip.sha256
```

PASS 후보는 아래로 표기한다.

```text
model_version    = model_v04_demo_masked_boundary_x1
profile_id       = DEMO_BLUE_01
demo_only        = true
input_preprocess = color_masked_event_v01
training_label   = boundary_neighbor_weight_0p25
final_evaluation = exact_cell
```

---

## 9. A/C 변경 통제

본 승인 범위의 A/C 영향은 다음과 같다.

| 항목 | 변경 |
|---|---|
| A NPU RTL | 없음 |
| A AXI/Register Map | 없음 |
| A Weight/Golden 형식 | 없음 |
| C Event/Control/Safety RTL | 없음 |
| Tensor shape/channel | 없음 |
| CNN layer/channel/kernel | 없음 |
| 8x8 Heatmap/Argmax | 없음 |
| Coordinate mapping | 없음 |
| Training target loss | **neighbor weight 0.25로 변경** |

B가 A/C 영향이 발생하는 추가 변경이 필요하다고 판단하면 본 실행을 중단하고 새 CR을 먼저
제출한다.

---

## 10. 승인 종료 조건

다음 중 하나가 발생하면 본 승인 범위는 종료된다.

- E3 FP32 FAIL 결과 제출
- E3 FP32 PASS + PTQ INT8 PASS 결과 제출
- E3 FP32 PASS + PTQ FAIL + QAT PASS/FAIL 결과 제출
- 동결 SHA 불일치
- 승인 명령 외의 학습 변수 변경 필요

종료 후에는 A의 다음 서면 회신 전까지 재실행하지 않는다.

---

## 11. B 회신 양식

`handoff/B_TO_A_V06_BOUNDARY_TRAINING_RESULT_001.md`에 다음 중 하나만 최종 판정으로 표시한다.

```text
[ ] PASS-FP32-PTQ
[ ] PASS-FP32-QAT
[ ] FAIL-BOUNDARY-X1
[ ] FAIL-INT8
[ ] BLOCKED-SHA-MISMATCH
[ ] BLOCKED-EXECUTION
```

반드시 포함할 항목:

```text
A 승인서 SHA-256
B 실행 커밋
실행 시작/종료 시간
실행 명령 SHA-256
Dataset/Split/Mask/init/train.py SHA-256
외부 Test access count
E2 exact vs E3 boundary 비교표
FP32 Gate 판정
INT8/PTQ/QAT 실행 여부와 근거
최종 산출물 SHA Manifest
```

---

## 12. A 승인 서명

```text
결정                  : APPROVED WITH FIXED CONDITIONS
승인 실험           : E3_BOUNDARY_X1_FP32
승인 FP32 후보 수    : 1
승인 변수           : distance_aware_neighbor_weight=0.25
조건부 PTQ           : FP32 Gate PASS 시 1회
조건부 QAT           : FP32 PASS + PTQ 미달 시 1회
외부 Test            : NOT APPROVED
A/C 인터페이스 변경 : 0
승인 기준 커밋     : eefda0774d99d3d948557aaeb10a6525598c61c0
승인일                : 2026-08-29
```
