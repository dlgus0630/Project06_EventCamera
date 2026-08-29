# B → A V06 E4 최종 납품 #001

## 한 페이지 요약

```text
Final decision               DEMO-MASKED-PASS / DEMO_ONLY
Model version                model_v04_demo_masked_radius1_x1
Profile ID                   DEMO_BLUE_01
Training after approval      0
New candidate after approval  0
External Test access         0
Checkpoint SHA               578d3aaa8ce20ff038c45d290e4b6d8cf6c2ab6ddfcfaed28a5f448754436a96  (승인값과 일치)
Final ZIP SHA                sidecar b_deliver_v04_demo_masked_radius1_x1_final.zip.sha256 참조
B repository branch          demo-blue-01-e4-radius1
B repository commit          manifest/b_delivery_manifest.json 의 b_repo_commit
verify command               §5 원문
verify result                PASS (exit code 0)
```

| 항목 | 내용 |
|---|---|
| 문서 ID | `B_TO_A_V06_E4_FINAL_DELIVERY_001` |
| 작성일 | 2026-08-30 |
| 발신 | B — Dataset / CNN / Quantization / Golden |
| 수신 | A — NPU RTL / SoC / PS Software / 최종 통합 |
| 근거 승인서 | `A_TO_B_V06_E4_DEMO_FINAL_APPROVAL_001` |
| 승인 기준 커밋 | `487b2a02dcbfb77fb77a6b591b0d20215f1ae3fa` |
| 최종 판정 | **`DEMO-MASKED-PASS`** |
| 적용 범위 | **`DEMO_ONLY` — 통제된 하루 시연 최종 시연용** |

> **Final ZIP SHA에 대한 설명**: 본 문서는 ZIP 내부에 포함되므로 자기 자신을 담은 ZIP의
> SHA-256을 본문에 적을 수 없다(자기참조 불가). 값은 sidecar 파일
> `b_deliver_v04_demo_masked_radius1_x1_final.zip.sha256`과 B 저장소 커밋 메시지에 기록한다.

---

## 1. 승인 이후 B가 한 일

```text
재학습                0회
새 후보 생성           0개
PTQ / QAT 재실행       0회
SCORE_TH 재선택        0회
radius / HSV / Mask 변경  0건
Label / Loss / Seed / Epoch 변경  0건
checkpoint 또는 INT8 Weight 교체  0건
외부 Test 540 접근     0건
재촬영                0건
```

**승인된 산출물을 다시 생성하지 않았다.** 이미 승인된 파일을 그대로 재포장했을 뿐이다.

승인서 §5의 재동결 SHA-256 13건을 포장 전에 전수 대조했고 **13건 모두 일치**했다.

---

## 2. 성능 (승인서 §1과 동일, 재측정 없음)

| Gate | 기준 | 실측 | 여유 | 판정 |
|---|---:|---:|---:|---|
| FP32 Validation exact Cell Accuracy | `≥90%` | `92.6418%` (1045/1128) | `+2.6418 pp` | PASS |
| INT8 Validation exact Cell Accuracy | `≥90%` | `92.0213%` (1038/1128) | `+2.0213 pp` | PASS |
| INT8 pixel error median | `≤4 px` | `0 px` | `4 px` | PASS |
| INT8 pixel error p95 | `≤8 px` | `8 px` | **`0 px`** | PASS |
| FP32→INT8 Accuracy 하락 | `≤2 pp` | `0.6206 pp` | `1.3794 pp` | PASS |
| FP32/INT8 Cell Agreement | `≥97%` | `97.0745%` (1095/1128) | **`0 frame`** | PASS |
| Integer Golden | bit-exact | PASS | — | PASS |
| Target TPR at `SCORE_TH=0` | `≥95%` | `99.8227%` | `+4.8227 pp` | PASS |
| No-target FPR at `SCORE_TH=0` | `≤1%` | `0.0000%` | `1.0000 pp` | PASS |

### 2.1 여유 0인 Gate 2건 — 경고 유지

승인서 §1의 지시대로 경고를 삭제하지 않고 최종 문서에 유지한다.

1. **FP32/INT8 Cell Agreement `1095/1128`은 기준선에 정확히 걸쳐 있다.** 여유 0 frame.
   `0.97 × 1128 = 1094.16` → 필요 `1095`건, 실측 `1095`건.
2. **INT8 pixel error p95가 `8 px`로 기준과 정확히 같다.** 여유 0 px.

**두 지표에 안전 마진이 없으므로 안정적 범용 모델로 해석해서는 안 된다.**
본 승인은 `DEMO_BLUE_01` 통제 조건의 하루 시연 범위에 한정된다.

### 2.2 `d=1` 오차 지속 구간 — 경고 유지

`d≥1`(8 px) 오차 90 프레임, 3 Frame 이상 연속 지속 6건, 최대 5 Frame.
승인서 §2.1에 따라 아래 조건에서 허용된 사항이며 축소·삭제하지 않는다.

```text
LOCK_CONFIRM_UPDATES        3 유지
TARGET_LOCK_RADIUS          기존 C 승인값 유지
SCORE_TH                    0 유지
Laser safety interlock      유지
SW1 laser_arm_hw            통합 시험 전까지 DOWN
```

`d≥2` 대형 오차는 `score=0` 무효 판정과 3연속 미충족으로 Servo에 도달하지 않는다.
상세는 `results/B_TO_A_V06_E4_LOCK_ANALYSIS_001.md` 참조.

---

## 3. 승인 모델 명칭과 인터페이스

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

> PS Color Gate가 통제된 하루 표적의 영역을 선택하고, FPGA INT8 NPU가 마스킹된
> Event Tensor에서 위치를 추론한다.

금지 표현:

- FPGA NPU 단독으로 임의의 물체를 인식한다.
- 외부 Test 또는 일반 환경에서 최종 성능이 검증됐다.
- `model_v04 FINAL`이 확정됐다.
- C 실물 Event 입력부터 레이저 조사까지 전 구간이 B 결과만으로 검증됐다.

### 3.1 A/C 인터페이스 영향

```text
A NPU RTL / AXI / Register Map      변경 없음
C Event / Control / Safety RTL      변경 없음
Input shape / Channel 의미           변경 없음
CNN layer / channel / kernel        변경 없음
8x8 Heatmap / Argmax                변경 없음
Coordinate mapping                  변경 없음
Weight 형식 OIHW signed INT8         변경 없음
Requant Q24 ties-away-from-zero     변경 없음 (bit-exact 검증 완료)
SCORE_TH                            0 유지 (Register 기본값 변경 없음)
```

변경된 것은 **PS측 입력 전처리 Color Mask dilation radius 4 → 1** 하나뿐이다.

---

## 4. 패키지 구성

```text
handoff/
  B_TO_A_V06_E4_FINAL_DELIVERY_001.md     본 문서
  B_MODEL_HANDOFF.md                       모델 인계 요약

model/
  e4_e2_radius1_x1_checkpoint.pt           FP32 checkpoint (승인 SHA)

weights/
  conv1_weight_int8.mem                    OIHW signed INT8
  conv2_weight_int8.mem
  conv3_weight_int8.mem
  conv4_weight_int8.mem
  requant_M.mem                            Q24 Multiplier
  scales.json                              demo_only=true 포함

test_vectors/
  case00/  input_event.hex, conv1~4_out.hex, result_xy.txt
  case01/
  case02/

preprocess/
  color_masked_event.py                    Mask 생성·적용
  color_masked_event_v02_radius1.json      HSV·dilation 고정값

results/
  e4_e2_radius1_x1_fp32_metrics.json
  e4_e2_radius1_x1_int8_metrics.json
  e4_e2_radius1_x1_score_th_calibration.json
  B_TO_A_V06_E4_LOCK_ANALYSIS_001.md

manifest/
  b_delivery_manifest.json
  manifest.sha256                          전 파일 SHA-256
```

**원본 Color Frame PNG와 비공개 Dataset NPZ는 포함하지 않았다.** Dataset/Session
provenance와 원본 SHA 집계는 `b_delivery_manifest.json`에 기록했다.

### 4.1 Integer Golden 내용

```text
case00  heatmap (4,3)  target (36,28)  score 43   출처 demo_blue_01_target_validation_002/sample_000312.npz
case01  heatmap (0,0)  target ( 4, 4)  score 101  단독 argmax
case02  heatmap (0,0)  target ( 4, 4)  score 0    zero-input
```

Golden 줄 수: conv1 `8192` / conv2 `4096` / conv3 `2048` / conv4 `64`.

---

## 5. A가 재현할 검증 명령

ZIP을 풀고 저장소 루트에서 실행한다.

```bash
PYTHONPATH=ai ./.venv/bin/python ai/verify_b_delivery.py \
  --root <압축 해제 경로> \
  --archive <최종 ZIP 경로> \
  --demo-only
```

B 실행 결과 (원문):

```text
[PASS] B delivery format / Version Lock / checksum
[PASS] checkpoint -> OIHW INT8 Weight / Q24 Multiplier
[PASS] case00~02 Conv1~4 Integer Golden bit-exact
[PASS] Argmax results
[PASS] ZIP  (35 files)
[DEMO_ONLY] model_version=model_v04_demo_masked_radius1_x1 demo_only=True
[DEMO_ONLY][VERIFIED] manifest.b_repo_commit 40자리 hash 형식 검사 PASS
[DEMO_ONLY][VERIFIED] ZIP 안에 b_delivery_manifest.json 포함 확인
[DEMO_ONLY][VERIFIED] ZIP .sha256 sidecar 검증 PASS
[DEMO_ONLY][SKIPPED-FINAL-ONLY] weights/tiny_cnn_fp32_model_v04.pt 전달물 사본 존재 검사
[DEMO_ONLY][SKIPPED-FINAL-ONLY] provenance/case00_source.npz 전달물 사본 존재 검사
[DEMO_ONLY][SKIPPED-FINAL-ONLY] handoff/B_TO_A_V05_RESPONSE_001.md / results/model_v04_*.json 필수 파일 존재 검사
exit code 0
```

### 5.1 건너뛴 검사 3건과 그 대체 수단

승인서 §7 체크리스트 대응을 위해 무엇을 건너뛰었고 무엇으로 대체했는지 명시한다.

| 건너뛴 FINAL 전용 검사 | 이유 | 대체 검증 |
|---|---|---|
| `weights/tiny_cnn_fp32_model_v04.pt` 사본 존재 | DEMO 패키지는 checkpoint를 `model/`에 둔다 | `manifest.checkpoint_path` 저장소 원본으로 conv1~4 Weight 전수 재계산 대조 |
| `provenance/case00_source.npz` 사본 존재 | 비공개 NPZ를 ZIP에 넣지 않는다 | `manifest.case_sources.case00` 저장소 원본과 CHW 바이트 대조 |
| `B_TO_A_V05_RESPONSE_001.md` / `results/model_v04_*.json` 존재 | V05 FINAL packaging 산출물이라 본 DEMO 범위에 없다 | 해당 없음 |

**실질 검증은 하나도 건너뛰지 않았다.** Integer Golden bit-exact, Weight 재계산, Q24
Multiplier, ZIP 목록·내용·checksum, manifest 전 항목 SHA, `b_repo_commit` 형식,
sidecar SHA는 모두 수행했다.

Version Lock의 `weight_v04` / `golden_v04` / `testvec_v04`는 DEMO에서도 정확 일치를
요구하며, 완화한 것은 `model_version` 하나뿐이다.

검증기가 실제로 동작함을 **1바이트 변조 negative test 4종**으로 확인했다.

| 변조 | 검출 |
|---|---|
| `case00/conv2_out.hex` 1바이트 | `Golden 불일치: case00/conv2/(0, 6, 4)` |
| `conv3_weight_int8.mem` 1바이트 | `checkpoint→Weight 불일치: conv3` |
| `scales.json` conv1 multiplier `+1` | `Multiplier 불일치: conv1` |
| DEMO 라벨 + `demo_only=false` | `DEMO 라벨인데 demo_only=False` |

Version Lock의 `weight_v04` / `golden_v04` / `testvec_v04`는 DEMO에서도 정확 일치를
요구한다. 완화한 것은 `model_version` 하나뿐이다.

---

## 6. 남은 한계 — 명시

승인서 §4에 따라 외부 Test 미평가 사실을 최종 Handoff에 명시한다.

```text
External Test 540           NOT EVALUATED  (A 승인 전까지 계속 잠금)
model_v04 FINAL             NOT APPROVED
일반 환경 일반화             미검증
A RTL 실기 대조              PENDING A
Zybo 보드 통합 시험          PENDING A
```

`92.0213%`는 `DEMO_BLUE_01` 조건의 Validation 1,128 프레임 수치이며 held-out 외부
Test 성능이 아니다. B는 A의 서면 지시 없이 외부 Test를 열지 않는다.

---

## 7. B 파트 상태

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

B는 승인서 §4에 따라 A의 서면 지시 없이 radius·HSV·Mask·Label·Loss·Seed·Epoch 변경,
FP32/PTQ/QAT 재실행, 두 번째 후보 생성, Validation 기반 추가 튜닝, 승인 checkpoint 또는
INT8 Weight 교체를 하지 않는다.
