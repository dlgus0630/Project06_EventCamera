# A → B V06 E4 DEMO 사후 승인 및 최종 납품 지시서 #001

| 항목 | 내용 |
|---|---|
| 문서 ID | `A_TO_B_V06_E4_DEMO_FINAL_APPROVAL_001` |
| 작성일 | 2026-08-30 |
| 발신 | A — NPU RTL / SoC / PS Software / 최종 통합 |
| 수신 | B — Dataset / CNN / Quantization / Golden |
| 대상 후보 | `E4_E2_RADIUS1_X1` |
| 운용 프로필 | `DEMO_BLUE_01` |
| B 기준 브랜치 | `demo-blue-01-e4-radius1` |
| B 기준 커밋 | `487b2a02dcbfb77fb77a6b591b0d20215f1ae3fa` |
| 승인 패키지 | `b_approval_v06_e4_radius1.zip` |
| 승인 패키지 SHA-256 | `b30c3af797c7ae85cbfd175a00b6979fb19f9b14a081020237398bedb78861ba` |
| 최종 판정 | **`DEMO-MASKED-PASS` 승인** |
| 승인 범위 | **통제된 파란 표적 최종 시연용 `DEMO_ONLY`** |
| 승인 제외 | `model_v04 FINAL`, 범용 물체 인식, 외부 환경 일반화 주장 |
| B에게 남은 작업 | **재학습 없이 최종 납품 패키지 1회 생성·제출** |

---

## 0. AI가 먼저 읽을 최종 지시

이 문서를 받은 B 또는 AI는 다음을 그대로 따른다.

1. `E4_E2_RADIUS1_X1`의 FP32 학습, PTQ INT8, `SCORE_TH=0`, Integer Golden 결과를
   `DEMO_ONLY` 범위에서 사후 승인된 결과로 처리한다.
2. **추가 학습·QAT·후보 탐색·재촬영·외부 Test 실행을 하지 않는다.**
3. 승인된 checkpoint와 Weight/Golden을 다시 생성하거나 바꾸지 않는다.
4. 아래 §6의 최종 납품 패키지만 생성한다.
5. 최종 패키지의 모든 SHA-256과 B 저장소의 40자리 commit hash를 기록한다.
6. 최종 제출물이 §7을 통과하면 B 파트를 완료 상태로 회신한다.

```text
Training              종료
Candidate selection   종료
PTQ / QAT             종료
SCORE_TH selection    종료
External Test 540     계속 잠금
Remaining B work      Packaging only
```

본 문서는 절차 위반을 일반적으로 허용하는 선례가 아니다. B가 위반 사항과 복구 절차를
숨기지 않고 제출했고, A가 결과·해시·A/C 영향 범위를 검토한 이번 후보에 한해 사후 승인한다.

---

## 1. A 검증 판정

A는 B 공개 저장소의 기준 브랜치/커밋과 승인 ZIP을 확인했다.

```text
Branch                  demo-blue-01-e4-radius1
Commit                  487b2a02dcbfb77fb77a6b591b0d20215f1ae3fa
Approval ZIP SHA-256    b30c3af797c7ae85cbfd175a00b6979fb19f9b14a081020237398bedb78861ba
ZIP integrity           PASS
approval/manifest       전 항목 SHA-256 PASS
External Test access    0
```

성능 판정:

| Gate | 기준 | 실측 | 여유 | 판정 |
|---|---:|---:|---:|---|
| FP32 Validation exact Cell Accuracy | `>=90%` | `92.6418%` (`1045/1128`) | `+2.6418 pp` | PASS |
| INT8 Validation exact Cell Accuracy | `>=90%` | `92.0213%` (`1038/1128`) | `+2.0213 pp` | PASS |
| INT8 pixel error median | `<=4 px` | `0 px` | `4 px` | PASS |
| INT8 pixel error p95 | `<=8 px` | `8 px` | **`0 px`** | PASS |
| FP32→INT8 Accuracy 하락 | `<=2 pp` | `0.6206 pp` | `1.3794 pp` | PASS |
| FP32/INT8 Cell Agreement | `>=97%` | `97.0745%` (`1095/1128`) | **`0 frame`** | PASS |
| Integer Golden | bit-exact | PASS | — | PASS |
| Target TPR at `SCORE_TH=0` | `>=95%` | `99.8227%` | `+4.8227 pp` | PASS |
| No-target FPR at `SCORE_TH=0` | `<=1%` | `0.0000%` | `1.0000 pp` | PASS |

Agreement와 p95는 기준선 여유가 없으므로 **안정적 범용 모델로 해석하지 않는다.** 그러나 사전에
정한 Gate 자체는 통과했으므로 `DEMO_BLUE_01` 통제 시연 후보로 승인한다.

---

## 2. B 요청 9건에 대한 A 회신

| 요청 | A 판정 | 조건/설명 |
|---|---|---|
| 1. E4 FP32 사후 승인 | **승인** | `E4_E2_RADIUS1_X1`, checkpoint SHA 고정 |
| 2. `ai/train.py` 변경 재동결 | **승인** | SHA `280e7675...adfe4`; 빈 Event 표본을 제외하지 않는 변경 |
| 3. `color_masked_event_v02_radius1` | **승인** | `DEMO_BLUE_01` PS 전처리 전용, SHA `f6533bc7...036a` |
| 4. E4 PTQ INT8 결과 | **승인** | INT8 6/6 Gate + Integer Golden PASS |
| 5. INT8/보정/내보내기/검증 코드 재동결 | **승인** | §5의 SHA로 고정 |
| 6. Agreement·p95 여유 0 수용 | **조건부 수용** | DEMO_ONLY 범위에서만 수용하고 최종 문서에 경고 유지 |
| 7. C LOCK 관점 측정 | **측정 결과 수용** | `d>=2` 3연속 0건, score 0 무효. `d=1` 최대 5 Frame은 아래 조건으로 수용 |
| 8. Packaging 3~6 필요 여부 | **필수** | §6에 지정한 자체완결형 최종 패키지 생성 |
| 9. `DEMO-MASKED-PASS` 승격 | **승인** | `model_v04 FINAL` 승격은 아님 |

### 2.1 `d=1` 오차 수용 범위

`d=1`은 NPU 좌표계에서 1 Cell, 즉 8 px 편차다. 최대 5 Frame 지속 구간이 있다는 사실을
삭제하거나 축소하지 않는다. 다음 조건으로 최종 시연에서 수용한다.

```text
LOCK_CONFIRM_UPDATES        3 유지
TARGET_LOCK_RADIUS          기존 C 승인값 유지
SCORE_TH                    0 유지
Laser safety interlock      유지
SW1 laser_arm_hw            통합 시험 전까지 DOWN
허용 범위                   파란 표적 통제 시연
```

이 승인은 C의 안전 제한값을 낮추거나 우회하라는 뜻이 아니다.

---

## 3. 승인 모델의 정확한 명칭

최종 산출물과 발표 자료에서는 다음 명칭을 사용한다.

```text
Model version       model_v04_demo_masked_radius1_x1
Profile ID          DEMO_BLUE_01
Decision            DEMO-MASKED-PASS
Scope               DEMO_ONLY
Preprocess          color_masked_event_v02_radius1
Architecture        TinyCNN x1, 2->8->16->32->1, bias 없음
Input               64x64x2 signed INT8
Output              8x8 Heatmap, YX raster FIRST_MAX
Coordinate          x=cell_x*8+4, y=cell_y*8+4
Weight              OIHW signed INT8
Requant             Q24, ties-away-from-zero
SCORE_TH            0, valid=(score > SCORE_TH)
```

허용 표현:

> PS Color Gate가 통제된 파란 표적의 영역을 제한하고, FPGA INT8 NPU가 마스킹된 Event Tensor에서 위치를 추론한다.

금지 표현:

- FPGA NPU 단독으로 임의의 물체를 인식한다.
- 외부 Test 또는 일반 환경에서 최종 성능이 검증됐다.
- `model_v04 FINAL`이 확정됐다.
- C 실물 Event 입력부터 레이저 조사까지 전 구간이 B 결과만으로 검증됐다.

---

## 4. 외부 Test와 추가 실행 통제

외부 Test 540개는 계속 다음 용도로 사용할 수 없다.

```text
Training              금지
Validation            금지
Calibration           금지
Threshold selection   금지
Candidate selection   금지
사후 성능 개선         금지
```

본 프로젝트의 남은 시간에는 외부 Test를 새로 열지 않는다. 외부 Test 미평가 사실을 최종
Handoff와 발표 한계에 명시한다. B는 A의 새 서면 지시 없이 다음을 하지 않는다.

- radius, HSV, Mask, Label, Loss, Seed, Epoch 변경
- FP32/PTQ/QAT 재실행
- 두 번째 후보 생성
- Validation 결과를 보고 추가 튜닝
- 승인 checkpoint 또는 INT8 Weight 교체

---

## 5. 재동결 SHA-256

다음 해시가 승인 기준이다. 최종 패키지 생성 과정에서 값이 달라지면 B는 임의로 계속하지 않고
차이 파일·이유·새 SHA를 최종 회신서에 표시한다.

| 대상 | SHA-256 |
|---|---|
| E4 FP32 checkpoint | `578d3aaa8ce20ff038c45d290e4b6d8cf6c2ab6ddfcfaed28a5f448754436a96` |
| FP32 metrics | `dbd0f70b2c926ad69c0ac9df447a615c59ba49a73a541e7a988ff95435e16392` |
| INT8 metrics | `72e4833bb31db697023e3dcde95d61580bcb98da9aac615e775d007878c3495e` |
| SCORE_TH calibration | `281e76cdcdfb4ce667708fc898229a7e2040763a3e12f9d7d758e425cba3b541` |
| 기존 DEMO delivery ZIP | `9fb9559edb8bdd484056b3186eda21fac706ed66ce94d5423aaaad7e4e820f4a` |
| `color_masked_event_v02_radius1.json` | `f6533bc7a8fe97e915ddd8dab7ff397086501a248eb142728c708ab222e47036` |
| `ai/train.py` | `280e7675cdbea4ec04a817ae9e64b35e77297602edd4d80c747b0dc3e70adfe4` |
| `ai/color_masked_event.py` | `c02d6993ce7ed92e1a8c86ecdb1cf60c6518780a6a66dd250af97efd0857f0f2` |
| `ai/eval_int8.py` | `47b569b89e7895dd146ba1dfd6b08c189308a8fe45b56be51945941d83dc9bc0` |
| `ai/calibrate_score_th.py` | `fce71cda6ac429d8a3ceed3a7bc24b26484a8e7c925450f5e505146652453902` |
| `ai/export_b_delivery.py` | `276fe6e573416c3ae8b6f9348cbcd63a5c3d82838339a819d118ad9897685f1f` |
| `ai/verify_b_delivery.py` | `872682033e66e963bf466ea1524ab6f2eca491a879bf4f16ed9813357ccf8812` |
| LOCK 분석 문서 | `836922578db74287691444116e62892bd2c50177716068efb4d1943432768cd2` |

---

## 6. B가 생성할 최종 납품 패키지

재학습은 하지 않고, 승인된 파일을 다음 구조로 포장한다. 파일명은 아래를 권장하며 동일한 의미가
분명한 이름이라면 변경할 수 있다.

```text
b_deliver_v04_demo_masked_radius1_x1_final.zip
b_deliver_v04_demo_masked_radius1_x1_final.zip.sha256
handoff/B_TO_A_V06_E4_FINAL_DELIVERY_001.md
```

ZIP 내부 필수 구조:

```text
handoff/
  B_TO_A_V06_E4_FINAL_DELIVERY_001.md
  B_MODEL_HANDOFF.md

model/
  e4_e2_radius1_x1_checkpoint.pt

weights/
  conv1_weight_int8.mem
  conv2_weight_int8.mem
  conv3_weight_int8.mem
  conv4_weight_int8.mem
  requant_M.mem
  scales.json

test_vectors/
  case00/
  case01/
  case02/

preprocess/
  color_masked_event.py
  color_masked_event_v02_radius1.json

results/
  e4_e2_radius1_x1_fp32_metrics.json
  e4_e2_radius1_x1_int8_metrics.json
  e4_e2_radius1_x1_score_th_calibration.json
  B_TO_A_V06_E4_LOCK_ANALYSIS_001.md

manifest/
  b_delivery_manifest.json
  manifest.sha256
```

`b_delivery_manifest.json` 필수 필드:

```json
{
  "model_version": "model_v04_demo_masked_radius1_x1",
  "profile_id": "DEMO_BLUE_01",
  "decision": "DEMO-MASKED-PASS",
  "scope": "DEMO_ONLY",
  "demo_only": true,
  "external_test_used": false,
  "score_th": 0,
  "b_repo_branch": "demo-blue-01-e4-radius1",
  "b_repo_commit": "40자리 최종 commit hash",
  "source_approval_commit": "487b2a02dcbfb77fb77a6b591b0d20215f1ae3fa",
  "checkpoint_sha256": "578d3aaa8ce20ff038c45d290e4b6d8cf6c2ab6ddfcfaed28a5f448754436a96"
}
```

개인정보 가능성이 있는 원본 Color Frame·비공개 NPZ는 ZIP에 넣지 않는다. 대신 Dataset/Session
provenance와 원본 SHA 집계는 문서 또는 Manifest로 남긴다.

### 6.1 최종 회신서 필수 내용

`B_TO_A_V06_E4_FINAL_DELIVERY_001.md`에 다음을 한 페이지 요약으로 먼저 적는다.

```text
Final decision               DEMO-MASKED-PASS / DEMO_ONLY
Training after approval      0
New candidate after approval 0
External Test access         0
Checkpoint SHA               승인값과 일치
INT8/Golden SHA              파일별 기재
Final ZIP SHA                64자리
B repository branch/commit   branch + 40자리 hash
verify command               명령 원문
verify result                PASS / exit code 0
```

---

## 7. B 파트 완료 Gate

아래를 모두 만족하면 B 파트를 **완료**로 처리한다.

```text
[ ] §6 최종 ZIP 생성
[ ] ZIP .sha256 sidecar 생성
[ ] ZIP 내부 manifest.sha256 전 항목 PASS
[ ] checkpoint SHA가 §5 승인값과 일치
[ ] weights/scales/Golden bit-exact 검증 PASS
[ ] demo_only=true / external_test_used=false 확인
[ ] b_repo_commit 40자리 기록
[ ] 원본 비공개 Dataset 혼입 0건
[ ] 최종 ZIP과 회신서를 B 저장소에 commit/push
[ ] A에게 파일명·SHA·branch·commit 전달
```

이 Gate 이후 B에게 요구되는 추가 학습 작업은 없다. A가 수행할 다음 작업은 B 완료 조건에
포함하지 않는다.

```text
A 작업 1   승인 B Weight/Golden을 A 저장소에 반영
A 작업 2   pack_weights 및 C header/Golden 재생성
A 작업 3   RTL 전체 회귀 및 ARM/host 검증
A 작업 4   A+C 전 기능 bitstream/XSA/ELF 재빌드
A 작업 5   Zybo 보드 통합 시험 및 최종 시연
```

---

## 8. 최종 상태 표기

B는 최종 회신 후 상태를 다음처럼 기록한다.

```text
B model development          COMPLETE
B quantization / Golden      COMPLETE
B final packaging            COMPLETE
Model decision               DEMO-MASKED-PASS
Deployment scope             DEMO_ONLY / DEMO_BLUE_01
model_v04 FINAL              NOT APPROVED
External Test                NOT EVALUATED
A RTL integration            PENDING A
Zybo final board validation  PENDING A
```

본 문서 수신 후 B는 승인된 산출물의 **최종 포장과 전달만 수행**하고, 완료 회신을 보내면 된다.
