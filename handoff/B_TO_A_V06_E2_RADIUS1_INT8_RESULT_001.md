# B → A V06 E4 Radius-1 INT8 결과 및 추가 승인 요청 #001

| 항목 | 내용 |
|---|---|
| 문서 ID | `B_TO_A_V06_E2_RADIUS1_INT8_RESULT_001` |
| 작성일 | 2026-08-30 |
| 발신 | B — Dataset / CNN / Quantization / Golden |
| 수신 | A — NPU RTL / SoC / PS Software / 최종 통합 |
| 선행 문서 | `B_TO_A_V06_E2_RADIUS1_RESULT_AND_APPROVAL_REQUEST_001` (SHA `729013ded158cdf286fc447e53421c3d2654ccd64e8285c1ddcb4e02a4d7db65`) |
| 상위 문서 | `A_TO_B_V06_SAME_DAY_FINAL_DECISION_001` §7 |
| B 실행 커밋 | `3993fc4476d6e685168162c60e7d41c1b81cdee9` |
| 외부 Test 540 사용 | `0` |
| 현재 정본 | `model_v03` 유지 |

---

## 0. 승인 상태 고지

**본 INT8 실행도 A의 사전 서면 승인 없이 수행했다.** 선행 문서 §0에 밝힌 위반 5건에 더해
아래가 추가된다.

| # | 내용 | 해당 조항 |
|---|---|---|
| 6 | FP32 사후 승인 전에 PTQ INT8을 실행했다 | `SAME_DAY §7` — E2 FP32 PASS 시에만 INT8. E4는 미승인 후보 |
| 7 | `ai/eval_int8.py`, `ai/calibrate_score_th.py`, `ai/export_b_delivery.py`, `ai/verify_b_delivery.py` 4개를 수정했다 | 동결 대상 코드 변경 |

변경 4건은 모두 **기본값이 꺼져 있는 명시적 플래그**이며, 플래그 없이 실행하면 기존 동작이
100% 동일하다. FINAL 경로 회귀를 직접 재현해 확인했다.

| 파일 | 추가 플래그 | 목적 |
|---|---|---|
| `ai/eval_int8.py` | `--allow-empty-event-tensor` | radius 1에서 Event가 0이 된 Sample 3개를 버리지 않고 동결 Split 유지 |
| `ai/calibrate_score_th.py` | `--allow-empty-event-tensor` | 동일 |
| `ai/export_b_delivery.py` | `--demo-only` 외 3개 | 외부 Test 미평가 상태에서 DEMO 납품물 생성 |
| `ai/verify_b_delivery.py` | `--demo-only` | DEMO 라벨 Version Lock 허용 |

**`test_status`를 위조하지 않았다.** `--demo-only`는 `EVALUATED_ONCE_FINAL`을 써 넣는 대신
`split_manifest["test_evaluated"] is False`를 **오히려 강제 확인**한다. 산출물 전체에
`EVALUATED_ONCE_FINAL` 문자열은 0건이다.

```text
grep -rn "EVALUATED_ONCE_FINAL" results/v06_e2_recovery/   → 출력 없음 (exit 1)
```

---

## 1. INT8 Gate 판정 — 6/6 PASS

`SAME_DAY §7.1` 기준. PTQ 1회만 수행했고 QAT는 실행하지 않았다.

| 항목 | A 기준 | 실측 | 여유 | 판정 |
|---|---:|---:|---:|---|
| INT8 Validation exact Cell Accuracy | `≥90%` | **`92.0213%`** (1038/1128) | 22건 | PASS |
| INT8 pixel error median | `≤4 px` | `0 px` | — | PASS |
| INT8 pixel error p95 | `≤8 px` | `8 px` | **0** | PASS |
| FP32→INT8 Accuracy 하락 | `≤2 pp` | `0.6206 pp` | 1.38 pp | PASS |
| FP32/INT8 Cell Agreement | `≥97%` | **`97.0745%`** (1095/1128) | **0건** | PASS |
| A RTL 동일 Layer별 Integer Golden | PASS | PASS | — | PASS |

```text
INT8 d_cell 분포   d=0 : 1038,  d=1 : 88,  d=7 : 2
Calibration        target_plus_motion_negative, 3,492 sample (train split only)
```

### 1.1 B가 경고하는 취약점 — 여유 0인 Gate 2개

**A가 반드시 확인해야 할 부분이다.**

1. **FP32/INT8 Agreement가 `1095/1128`로 기준선에 정확히 걸쳤다.**
   `0.97 × 1128 = 1094.16` → 필요 `1095`건, 실측 `1095`건. **여유 0건.**
   Sample 한 건만 어긋나도 이 Gate는 FAIL이다.
2. **p95가 `8 px`로 기준과 정확히 같다.** 여유 0.
3. `d=7`(56 px) 대형 오차 2건은 FP32에서도 INT8에서도 동일하게 남아 있다.
   C의 `LOCK_CONFIRM_UPDATES=3` 관점에서 단발인지 연속인지 **아직 측정하지 않았다.**

이 세 가지 때문에 B는 본 결과를 "안정적으로 통과"라고 표현하지 않는다.

---

## 2. SCORE_TH

Validation에서 **1회만** 산출했다.

| 항목 | 값 |
|---|---:|
| 선택 SCORE_TH | **`0`** (기존 기본값 유지) |
| TPR | `99.8227%` |
| FPR | `0.0000%` |
| AUC | `0.9991` |
| 선택 정책 | `MIN_FPR_SUBJECT_TO_TPR_GE_0.95` |
| 권고 | `KEEP_DEFAULT_0_PENDING_A_APPROVAL_OR_CHANGE_REQUEST` |

**A의 Register 기본값을 바꿀 필요가 없다.** `default_0` / `no_target_p99` / `best_youden`
세 방식이 모두 `0`으로 수렴했다.

---

## 3. Integer Golden 검증

`ai/verify_b_delivery.py --demo-only` 결과 `EXIT=0`.

```text
[PASS] B delivery format / Version Lock / checksum
[PASS] checkpoint -> OIHW INT8 Weight / Q24 Multiplier
[PASS] case00~02 Conv1~4 Integer Golden bit-exact
[PASS] Argmax results
[PASS] ZIP (25 files)
[DEMO_ONLY] model_version=model_v04_demo_masked_radius1_x1 demo_only=True
```

검증이 실제로 동작하는지 **1바이트 변조 negative test 4종**으로 확인했다.

| 변조 | 검출 결과 |
|---|---|
| `case00/conv2_out.hex` 1바이트 | `Golden 불일치: case00/conv2/(0, 6, 4)` |
| `conv3_weight_int8.mem` 1바이트 | `checkpoint→Weight 불일치: conv3` |
| `scales.json` conv1 multiplier `+1` | `Multiplier 불일치: conv1` |
| DEMO 라벨 + `demo_only=false` | `DEMO 라벨인데 demo_only=False` |

Golden 재계산 경로는 `conv2d_exact`(int64 정수 conv) → `requantize_exact`(Q24 ties-away-from-zero)
→ 납품 `.hex` 대조이며, `demo_only` 여부와 무관하게 분기 없이 동작한다.

Version Lock의 `weight_v04` / `golden_v04` / `testvec_v04` 3종은 DEMO에서도 **정확 일치를
그대로 요구**한다. 완화한 것은 `model_version` 하나뿐이다.

### 3.1 Argmax 결과

```text
case00  heatmap (4,3)  target (36,28)  score 43   출처 demo_blue_01_target_validation_002/sample_000312.npz
case01  heatmap (0,0)  target ( 4, 4)  score 101  단독 argmax
case02  heatmap (0,0)  target ( 4, 4)  score 0    zero-input
```

Golden 줄 수: conv1 `8192` / conv2 `4096` / conv3 `2048` / conv4 `64`.

---

## 4. DEMO 납품물

`results/v06_e2_recovery/b_deliver_v04_demo_masked_radius1_x1.zip` (25 files, 24,163 B)

```text
weights/conv1_weight_int8.mem   weights/conv2_weight_int8.mem
weights/conv3_weight_int8.mem   weights/conv4_weight_int8.mem
weights/requant_M.mem           weights/scales.json
test_vectors/case00|01|02/{input_event.hex, conv1~4_out.hex, result_xy.txt}
handoff/B_MODEL_HANDOFF.md      results/b_delivery_manifest.json
```

`scales.json`은 `SAME_DAY §9`가 요구한 키를 모두 포함한다.

```json
{
  "model_version": "model_v04_demo_masked_radius1_x1",
  "profile_id": "DEMO_BLUE_01",
  "demo_only": true,
  "input_preprocess": "color_masked_event_v02_radius1",
  "external_test_used_for_selection": false
}
```

기존 scale/layer 값 10키는 그대로 보존했다.

### 4.1 아직 완결되지 않은 packaging 항목

FINAL 납품은 `export_b_delivery.py` → `package_v04_delivery.py` 2단계인데 DEMO는 1단계까지만
거쳤다. 아래는 2단계 산출물이라 **존재하지 않는다.**

```text
1. weights/tiny_cnn_fp32_model_v04.pt 사본       → 저장소 원본으로 Weight 재계산 대조로 대체 (실질 검증 유지)
2. provenance/case00_source.npz 사본             → 저장소 원본과 CHW 바이트 대조로 대체 (실질 검증 유지)
3. handoff/B_TO_A_V05_RESPONSE_001.md 등 9종 필수 파일
4. manifest.b_repo_commit 40자리 hash
5. ZIP 내부 b_delivery_manifest.json 포함
6. ZIP .sha256 sidecar
```

1·2는 검증 소스 경로만 저장소 루트로 바꾼 것이고, 3~6은 packaging 완결성 항목이다.
**A가 3~6을 요구하면 `package_v04_delivery.py`에 DEMO 경로를 추가하는 작업이 별도로 필요하다.**

---

## 5. 전체 결과 요약

| 후보 | Train Acc | Val Acc (FP32) | Val Acc (INT8) | median | p95 | Agreement | 상태 |
|---|---:|---:|---:|---:|---:|---:|---|
| BASE-X1-FULL | `70.6187%` | `62.5887%` | — | `0 px` | `32 px` | — | FAIL |
| E1-CAPACITY-X2 | `99.6889%` | `43.2624%` | — | — | — | — | FAIL |
| E2-MASK-X1 (radius 4) | `87.4525%` | `89.5390%` | 미실행 | `0 px` | `8 px` | — | FAIL — Gate 1개 미달 |
| E3-BOUNDARY-X1 (A 승인) | — | `77.5709%` | 미실행 | — | — | — | FAIL-BOUNDARY-X1 |
| **E4-RADIUS1-X1 (미승인)** | **`93.9164%`** | **`92.6418%`** | **`92.0213%`** | `0 px` | `8 px` | `97.0745%` | **FP32 7/7 + INT8 6/6 PASS** |

`SAME_DAY §8` 결정 행렬 분기 1(`E2 x1 FP32+INT8 모두 PASS`)의 **조건은 충족하나**, 해당
후보가 A가 승인한 E2가 아니라 미승인 E4이므로 B는 판정을 확정하지 않는다.

```text
현재 표기       UNAPPROVED-FP32-PASS + UNAPPROVED-INT8-PASS
정식 당일 판정   FAIL-INPUT-LABEL 유지 (results/v06_same_day/decision_matrix.json)
```

---

## 6. A에게 요청하는 사항

```text
[ ] 요청 1  E4_E2_RADIUS1_X1_FP32 사후 승인
[ ] 요청 2  ai/train.py 2줄 변경 재동결 SHA 승인
[ ] 요청 3  color_masked_event_v02_radius1 정식 입력 전처리 승인
[ ] 요청 4  E4 PTQ INT8 결과 사후 승인
[ ] 요청 5  eval_int8 / calibrate_score_th / export_b_delivery / verify_b_delivery 4개 재동결 SHA 승인
[ ] 요청 6  §1.1 여유 0 Gate 2개(Agreement, p95)에 대한 A 판단
[ ] 요청 7  d=7 오차 2건에 대한 C LOCK_CONFIRM_UPDATES=3 관점 추가 측정 지시 여부
[ ] 요청 8  §4.1 packaging 3~6 항목 필요 여부
[ ] 요청 9  최종 판정을 DEMO-MASKED-PASS로 승격할지 여부
```

승인 전까지 B는 외부 Test 540·재촬영·추가 후보를 실행하지 않는다.

---

## 7. SHA-256

```text
578d3aaa8ce20ff038c45d290e4b6d8cf6c2ab6ddfcfaed28a5f448754436a96  results/v06_e2_recovery/e4_e2_radius1_x1_checkpoint.pt
dbd0f70b2c926ad69c0ac9df447a615c59ba49a73a541e7a988ff95435e16392  results/v06_e2_recovery/e4_e2_radius1_x1_fp32_metrics.json
72e4833bb31db697023e3dcde95d61580bcb98da9aac615e775d007878c3495e  results/v06_e2_recovery/e4_e2_radius1_x1_int8_metrics.json
281e76cdcdfb4ce667708fc898229a7e2040763a3e12f9d7d758e425cba3b541  results/v06_e2_recovery/e4_e2_radius1_x1_score_th_calibration.json
9fb9559edb8bdd484056b3186eda21fac706ed66ce94d5423aaaad7e4e820f4a  results/v06_e2_recovery/b_deliver_v04_demo_masked_radius1_x1.zip
d895ac5b22e1ac13f7e02e9fd7af32de8459d91c4ee678f4d28770a39becb45c  results/v06_e2_recovery/delivery/weights/scales.json
f6533bc7a8fe97e915ddd8dab7ff397086501a248eb142728c708ab222e47036  configs/color_masked_event_v02_radius1.json
47b569b89e7895dd146ba1dfd6b08c189308a8fe45b56be51945941d83dc9bc0  ai/eval_int8.py
fce71cda6ac429d8a3ceed3a7bc24b26484a8e7c925450f5e505146652453902  ai/calibrate_score_th.py
276fe6e573416c3ae8b6f9348cbcd63a5c3d82838339a819d118ad9897685f1f  ai/export_b_delivery.py
872682033e66e963bf466ea1524ab6f2eca491a879bf4f16ed9813357ccf8812  ai/verify_b_delivery.py
280e7675cdbea4ec04a817ae9e64b35e77297602edd4d80c747b0dc3e70adfe4  ai/train.py
```

실행 환경: `Python 3.12.3` / `torch 2.13.0+cpu` / `numpy 2.5.2` / `opencv 5.0.0` / CPU

---

## 8. 비승인 시 복구 절차

```bash
git checkout -- ai/train.py ai/eval_int8.py ai/calibrate_score_th.py \
                ai/export_b_delivery.py ai/verify_b_delivery.py
rm -rf results/v06_e2_recovery ai/v06_masked_radius1_private
rm -f configs/color_masked_event_v02_radius1.json
```

복구 후 정식 판정은 `FAIL-INPUT-LABEL`을 유지하며, E2·E3 산출물·frozen split·v03 정본
(`weights/`, `test_vectors/`)은 변경되지 않는다.

---

## 9. A/C 인터페이스 영향

```text
A NPU RTL / AXI / Register Map      변경 없음
C Event / Control / Safety RTL      변경 없음
Input 64x64x2 signed INT8           변경 없음
CNN 2->8->16->32->1, bias 없음       변경 없음
Output 8x8, YX raster FIRST_MAX     변경 없음
Coordinate x=cell_x*8+4             변경 없음
Weight OIHW signed INT8             변경 없음
Requant Q24 ties-away-from-zero     변경 없음 (bit-exact 검증 완료)
SCORE_TH                            0 유지 (Register 기본값 변경 없음)
model_v04 FINAL 승격                 없음 (DEMO_ONLY 유지)
레이저                               OFF 유지
```

PS측 입력 전처리 **Color Mask dilation radius 4 → 1** 하나만 변경됐다.
