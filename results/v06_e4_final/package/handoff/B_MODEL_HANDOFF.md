# B Handoff — Model·Quantization·Integer Golden

> ## [DEMO_ONLY] 시연 전용 산출물 — 최종 전달물 아님
>
> - 이 산출물은 **DEMO_ONLY** 다 (`demo_only=true`, `profile_id=DEMO_BLUE_01`, `model_version=model_v04_demo_masked_radius1_x1`, `input_preprocess=color_masked_event_v02_radius1`).
> - **외부 Test Set은 한 번도 평가하지 않았다.** 후보 선택·Quantization Calibration·case 선정 어디에도 외부 Test를 쓰지 않았다 (`external_test_used_for_selection=false`). 따라서 Test 관련 수치는 전부 `NOT_EVALUATED` 이며, 이 문서의 Test 칸에 적힌 숫자는 없다.
> - `case00` 은 held-out Test Split이 아니라 **validation Split** 에서 골랐다.
> - 건너뛴 FINAL 전용 점검:
>   - Split Manifest 최종 Test 평가 상태(test_status) Gate — 대신 test_evaluated is False 를 확인했다.
>   - case00 후보를 held-out 외부 Test Split에서 고르는 절차 — 대신 Validation Split에서 골랐다 (외부 Test는 열지 않았다).
>   - Quantization Calibration Sample을 --dataset-dir 한 폴더 안에서만 수집하는 절차 — 대신 Split Manifest의 Train Split 경로가 있는 원본 Session 폴더에서 같은 검증·품질필터로 직접 읽었다.
>   - checkpoint.test_metrics 기반 Test Cell Accuracy / Test Target Mean MAE 기재 — checkpoint.test_metrics 가 None 이라 NOT_EVALUATED 로 적었다 (수치를 만들어 넣지 않았다).
>   - INT8 Test 실측·CPU Latency·Train History provenance 반영 — 해당 results/*.json 이 없어 PENDING 으로 남았다.
>   - provenance checksum 기준 경로 — staging workspace 대신 저장소 root 기준으로 계산했다 (원본 파일은 저장소에만 있다).
>
> A 회귀 승인 근거나 `docs/integration_manifest.md` 버전 갱신 근거로 쓸 수 없다. 최종 전달물은 외부 Test 평가를 거친 FINAL 경로로 다시 생성해야 한다.

> 상태: **CANDIDATE — A 회귀 승인 대기 · `model_v04` / `weight_v04` / `golden_v04` / `testvec_v04`**
>
> 소유: B · 상위 권한: `docs/TEAM_COMMON_AI_INTEGRATION_SPEC.md`
>
> **이 문서는 `ai/export_b_delivery.py` 의 `build_handoff_markdown()` 이 생성한다.**
> 손으로 고치면 다음 export 때 지워지므로 생성기를 고친다.
> 확인하지 않은 값은 추정하지 않고 `PENDING` 으로 둔다.

## 1. Version

```text
MODEL          = model_v04
WEIGHT         = weight_v04
GOLDEN         = golden_v04
TEST_VECTOR    = testvec_v04
DATASET        = ai/v06_masked_radius1_private/demo_blue_01_target_validation_002 (품질 사용 1128 / 전체 1128)
BASE_SPEC      = common_v1.5
SOURCE_CKPT    = results/v06_e2_recovery/e4_e2_radius1_x1_checkpoint.pt
CKPT_BASE_SPEC = common_v1.5
```

공통 지침 §13 Version Lock 에 따라 네 버전을 함께 올린다. 혼용하지 않는다.
A 는 `weights/scales.json` 의 네 버전 문자열이 위와 같은지 확인한 뒤 RTL 비교를 시작한다.

Freeze 근거 문서:

- `docs/D3_FREEZE_APPROVAL_A_TO_B_001.md`
- `docs/D3_FREEZE_REQUEST_A_001.md`
- 저장소 참고 경로: `docs/B_TO_A_DELIVERY_SPEC.md`

## 2. 입력·출력 Shape

| 항목 | Shape / dtype / order | 비고 |
|---|---|---|
| NPU Input | `64×64×2`, signed INT8, CHW | 실제값 `0~127`, FP32 변환은 `input_int8 / 127.0` |
| `conv1` | `8×32×32`, signed INT8, CHW | `3×3` / stride 2 / pad 1 / bias 없음 / ReLU / clamp `[0,127]` |
| `conv2` | `16×16×16`, signed INT8, CHW | `3×3` / stride 2 / pad 1 / bias 없음 / ReLU / clamp `[0,127]` |
| `conv3` | `32×8×8`, signed INT8, CHW | `3×3` / stride 2 / pad 1 / bias 없음 / ReLU / clamp `[0,127]` |
| `conv4` | `1×8×8`, signed INT8, CHW | `1×1` / stride 1 / pad 0 / bias 없음 / ReLU 없음 / clamp `[-128,127]` |
| Heatmap | `8×8×1`, signed INT8 | `conv4` 출력 그대로. ReLU 없음 |
| Target | `(valid, x, y, score)` | 아래 Argmax 규칙 |

- Weight Layout: `OIHW`, Cross-Correlation, kernel flip 없음
- Argmax 주사 순서: `YX_RASTER`, 동점 규칙: `FIRST_MAX` (`np.argmax(flatten)` 과 같다)
- Heatmap Cell → 픽셀 좌표 환산: `x = cell_x * 8 + 4`, `y = cell_y * 8 + 4`
- `target_valid = (heatmap_max_score > SCORE_TH)` (공통 지침 §16.1). `SCORE_TH` 는 §8 참조 — 기본값 `0` 을 유지한다

## 3. Dataset·Label

- Dataset 버전·출처: `ai/v06_masked_radius1_private/demo_blue_01_target_validation_002` — 전체 1128 Sample 중 Target Cell Positive Event 품질 필터를 통과한 1128 Sample 사용, 0 Sample 제외. 파랑 단색 마커를 사용하고 카메라 제조사 기본 자동 제어를 유지했으며, Train 2회와 독립 Validation/Test 재설치 Session으로 촬영했다
- Train/Validation/Test 분할: 2893 / 1128 / 0 (촬영 Session 역할 고정 분할, 고정 seed `42`, 분할 기록은 `results/v06_e2_recovery/e4_e2_radius1_x1_split.json`)
- Label 생성 방식: **실제 표적 중심**. 색상 마커 Color/Blob 검출 (`ai/dataset.py` 의 `detect_target_marker`). 같은 순간의 표적 중심 좌표를 `8×8` One-hot Heatmap 으로 변환해 학습 Label 로 쓴다
- 실제 표적 중심 Label 확인: NPZ 의 `label_source` 가 전체 1128 Sample 전량 `TARGET_MARKER` 다. `validate_dataset_sample` 이 레이저 계열 `label_source` 를 거부하므로 금지된 Sample 의 학습 혼입은 기계적으로 차단된다
- 학습·평가 품질 기준: active Event `0~8192`, 정답 Cell Positive Event `>= 0`, 정답 Cell 전체 Event `>= 0`, target/active `>= 0.0`, Positive Energy Argmax 일치 `False`. 정답 위치의 Event 근거가 부족한 Sample은 저장·학습·평가에서 제외한다
- Laser 점을 학습 대상으로 사용하지 않았는지: **사용하지 않았다.** 레이저는 NPU 좌표를 따라가는 출력 장치다. `ai/dataset.py` 의 레이저 검출 경로 (`detect_red_laser` / `--mode laser`) 는 좌표 Mapping 진단 전용으로만 남아 있다
- `8×8` Cell 커버리지: 64/64 Cell 수집 완료
- 상세 근거(저장소 참고 경로): `handoff/B_TO_A_DATASET_LABEL_CONFIRM_001.md` §7 · 2026-08-22 규격 정정 (공통 지침 `v1.5` §4 / 개발 계획 §7.1·§7.2 / 역할 분담 `v1.6` §4.1)

### 3.1 재현성 지문

| 파일 | Bytes | sha256 |
| --- | ---: | --- |
| `results/v06_e2_recovery/e4_e2_radius1_x1_checkpoint.pt` | 29635 | `578d3aaa8ce20ff038c45d290e4b6d8cf6c2ab6ddfcfaed28a5f448754436a96` |
| `results/v06_e2_recovery/e4_e2_radius1_x1_split.json` | 473763 | `619ace4a3d744242a4f362628312e006a3a44f9df7eb09aecdc7a98cf9b8b0d0` |
| `results/v06_e2_recovery/e4_e2_radius1_x1_score_th_calibration.json` | 15908 | `281e76cdcdfb4ce667708fc898229a7e2040763a3e12f9d7d758e425cba3b541` |

## 4. Weight·Quantization

### 4.1 Weight 파일과 checksum

| 파일 | Bytes | sha256 |
| --- | ---: | --- |
| `weights/conv1_weight_int8.mem` | 432 | `dc607e93a9a96093cfb0b45717359ea49aa515c1060ba3b487947eab666f5976` |
| `weights/conv2_weight_int8.mem` | 3456 | `08972082cde8cde65126139e77ba161202e0262f5810807a24ffbba852c32bd5` |
| `weights/conv3_weight_int8.mem` | 13824 | `ecd55cc27bc3a65ab702aea7ea869996d8f059792fb90f7f74a419c9bb60b1f8` |
| `weights/conv4_weight_int8.mem` | 96 | `80175a34fcecea5989d5b99bfd9ac79b58ff61dd3556473f936a8483c13c056f` |
| `weights/requant_M.mem` | 36 | `3a1917a90cbc73002a6ba1484d5a74f8513cb0fa45f27355b95352c7fb69b600` |
| `weights/scales.json` | 2139 | `d895ac5b22e1ac13f7e02e9fd7af32de8459d91c4ee678f4d28770a39becb45c` |

### 4.2 Layout·dtype·shape

- Layout `OIHW`, dtype signed INT8, 파일은 `.mem` 1 줄 1 값 Hex
- Flatten 순서는 `weight.reshape(-1)` 즉 `O → I → H → W`
- `conv1_weight_int8.mem`: `8×2×3×3` = 144 값
- `conv2_weight_int8.mem`: `16×8×3×3` = 1152 값
- `conv3_weight_int8.mem`: `32×16×3×3` = 4608 값
- `conv4_weight_int8.mem`: `1×32×1×1` = 32 값
- `requant_M.mem`: Layer 순서 `conv1 → conv2 → conv3 → conv4`, 32bit unsigned Hex 4 줄

### 4.3 Scale / Multiplier / Shift

| Layer | Weight Scale | Output Scale | Multiplier | Shift | Clamp |
|---|---:|---:|---:|---:|---|
| `conv1` | 0.005654846 | 0.020739285 | 36020 | 24 | `[0,127]` |
| `conv2` | 0.008311560 | 0.030802113 | 93889 | 24 | `[0,127]` |
| `conv3` | 0.006309770 | 0.101542570 | 32112 | 24 | `[0,127]` |
| `conv4` | 0.015492739 | 0.983176704 | 26845 | 24 | `[-128,127]` |

### 4.4 Rounding / Clamp

- 방식: 대칭 per-layer Weight Quantization + Calibration 기반 Activation Scale
- Rounding: `ties-away-from-zero`
- Requant: `(acc * M) >> 24` 뒤 위 표의 Clamp 적용
- Conv1~3 은 ReLU 라 하한이 `0`, Conv4 는 ReLU 가 없어 하한이 `-128` 이다

### 4.5 생성 명령과 random seed

```bash
# A/B/C 후보는 Validation-only로 비교한다.
PYTHONPATH=ai ./.venv/bin/python ai/run_v04_candidates.py
PYTHONPATH=ai ./.venv/bin/python ai/compare_v04_candidates.py
PYTHONPATH=ai ./.venv/bin/python ai/compare_v04_int8_calibration.py
PYTHONPATH=ai ./.venv/bin/python ai/select_v04_temporal_gate.py
# 선택 완료 후 strict Test와 외부 Test를 각각 한 번만 연다.
PYTHONPATH=ai ./.venv/bin/python ai/finalize_v04_candidate.py
PYTHONPATH=ai ./.venv/bin/python ai/calibrate_score_th.py
PYTHONPATH=ai ./.venv/bin/python ai/eval_int8.py
PYTHONPATH=ai ./.venv/bin/python ai/eval_temporal_external_v04.py --confirm-final
PYTHONPATH=ai ./.venv/bin/python ai/package_v04_delivery.py
PYTHONPATH=ai ./.venv/bin/python ai/verify_b_delivery.py
```
FP32 학습 seed는 `42`, 선택 checkpoint의 best epoch는 `155`다. 현재 전달물은 고정된 model_v04 checkpoint에서 재생성한다.

## 5. Test Vector·Integer Golden

### 5.1 입력 Vector 파일과 checksum

| 파일 | Bytes | sha256 |
| --- | ---: | --- |
| `test_vectors/case00/input_event.hex` | 24576 | `dd4ee096b01e17d270ef21713862055872c527274a35b33a8ff6e70a0c5cdc5d` |
| `test_vectors/case01/input_event.hex` | 24576 | `4f5408a7c247678cd03f493217437c1968bb59bc608c17328079911faecaf8d1` |
| `test_vectors/case02/input_event.hex` | 24576 | `05c6c9fbcd84d2088da6dda39a9c008b2b5db0d71fe0945fc10aee7a815b16df` |

### 5.2 Layer별 Golden 파일과 checksum

| 파일 | Bytes | sha256 |
| --- | ---: | --- |
| `test_vectors/case00/conv1_out.hex` | 24576 | `40ee265af00a26f5b20066b69889a742617ba0ba72d3fd79fd1284bca7345ee0` |
| `test_vectors/case00/conv2_out.hex` | 12288 | `04da75ef8ed401f6dabc30bafaff10894ee10a4b6ed2baab47d86b6817843d13` |
| `test_vectors/case00/conv3_out.hex` | 6144 | `ed7e74b004f487d932106bea806d14640f4253ef5e2358f077ebfd2a320a806b` |
| `test_vectors/case00/conv4_out.hex` | 192 | `778ef2fc4acdf1925a1be59d3dc04f90a984aa0275d5018835a1cbcbae0799eb` |
| `test_vectors/case00/result_xy.txt` | 64 | `b99acb145e04ccfb1f1f5706c27fdc6a7a56165e5ea5db9c5a3d9941d7045b27` |
| `test_vectors/case01/conv1_out.hex` | 24576 | `fc256bd7b0a33466ff7f2bb9113cc50cd5f0e56617449b0ea0c3f1094ab7935d` |
| `test_vectors/case01/conv2_out.hex` | 12288 | `1dc721bf592874c90be64442fe8abd1762d46226a9344ec51c59bc233155c83b` |
| `test_vectors/case01/conv3_out.hex` | 6144 | `9b4c698036ad1942d6c392e5c69b57a1f1728f43964c6320b56d6871e1517663` |
| `test_vectors/case01/conv4_out.hex` | 192 | `dbf5bc01949ca90db56ca4a9d3029cdc0d45ee0282e3d44ab680b953a6f8ac2d` |
| `test_vectors/case01/result_xy.txt` | 63 | `42ca7551ebc1161f40d4e05d19f775477ef3b36f36f157b10d4ef8d947611273` |
| `test_vectors/case02/conv1_out.hex` | 24576 | `05c6c9fbcd84d2088da6dda39a9c008b2b5db0d71fe0945fc10aee7a815b16df` |
| `test_vectors/case02/conv2_out.hex` | 12288 | `9b5ee346b05d90d1d624ecfcfb8a45471128a2734fd684cadee0f03a33439cc5` |
| `test_vectors/case02/conv3_out.hex` | 6144 | `66574729a2d31292bb89122c36f03893f93e797504cfea4f6d4616cd6e6fc402` |
| `test_vectors/case02/conv4_out.hex` | 192 | `c50718f4f11455951654fa9f73972527baa9ab61e411a89e381185d116c4d6f0` |
| `test_vectors/case02/result_xy.txt` | 61 | `0865f00e202fe7f4bf9e161beb7e32b007d9b8fb3254b9b5d9ce8c24cdb16f0b` |

Golden Tensor 는 입력 Vector 와 같은 `test_vectors/caseNN/` 에 둔다. 중복 사본은 만들지 않고 이 checksum 표를 bit-exact 기준으로 사용한다.

### 5.3 재현 명령

```bash
./.venv/bin/python ai/export_b_delivery.py \
    --checkpoint results/v06_e2_recovery/e4_e2_radius1_x1_checkpoint.pt \
    --dataset-dir ai/v06_masked_radius1_private/demo_blue_01_target_validation_002 \
    --split-manifest results/v06_e2_recovery/e4_e2_radius1_x1_split.json
```

정수 추론 경로 `run_integer_inference()` 는 결정론적이라 같은 checkpoint 에서 항상 같은 byte 가 나온다. 위 checksum 이 재현 판정 기준이다.

### 5.4 Argmax / `target_valid` 판정 결과

| Case | 출처 | Heatmap (x, y) | Target (x, y) | Score | `target_valid` (`SCORE_TH=0`) |
| --- | --- | --- | --- | ---: | --- |
| `case00` | `ai/v06_masked_radius1_private/demo_blue_01_target_validation_002/sample_000312.npz` | (4, 3) | (36, 28) | 43 | `true` |
| `case01` | `synthetic_boundary_corner` | (0, 0) | (4, 4) | 101 | `true` |
| `case02` | `synthetic_zero_input` | (0, 0) | (4, 4) | 0 | `false` |

- `case00`: 실제 Dataset Sample. 출처 `ai/v06_masked_radius1_private/demo_blue_01_target_validation_002/sample_000312.npz`
- `case01`: `synthetic_boundary_corner` — 결정론적 합성 경계 텐서다. 실제 Dataset Sample 이 아니다. y=0 / y=63 / x=0 / x=63 네 변 512 픽셀이 전부 0 이 아니고 네 모서리는 127 이라서, pad=1 경계 처리가 틀리면 이 벡터에서 결과가 어긋난다
- `case01` 의 표적은 Heatmap 모서리 셀 `(0,0)` 이다 (최대값 101, 동점 1개, 2등과 격차 47). `docs/B_TO_A_DELIVERY_SPEC.md` §5-3 의 "표적이 모서리" 규정과 일치한다
- `case02`: `synthetic_zero_input` — 전 0 입력. max score `0` 라 `SCORE_TH=0` 에서 `target_valid=false` 다

## 6. 품질·성능

| 항목 | 결과 | 환경·명령 |
|---|---:|---|
| Validation Cell Accuracy | 0.9264 | `ai/train.py` best epoch 155 |
| Validation Target Mean MAE | 0.397 px | 같은 실행 |
| Test Cell Accuracy | NOT_EVALUATED | 같은 실행 |
| Test Target Mean MAE | NOT_EVALUATED | 같은 실행 |
| FP32 Cell Accuracy | PENDING | |
| INT8 Cell Accuracy | PENDING | `ai/eval_int8.py` 미실행 |
| FP32↔INT8 차이 | PENDING | |
| CPU FP32 Latency | PENDING | 미측정 |
| CPU INT8 Golden Latency | PENDING | 미측정 |

- INT8 실측치가 없어 PENDING 으로 남긴다.
- CPU latency 실측치가 없어 PENDING으로 남긴다.
- 원본 수치(저장소 참고 경로): `results/model_v04_int8_accuracy.json` · `results/model_v04_fp32_accuracy_report.md`

## 7. A/C 영향과 승인 요청

### A 가 적용해야 할 파일·Parameter

- `weights/*.mem` 4 개와 `weights/requant_M.mem`, `weights/scales.json` 을 `weight_v04` 로 교체한다
- Requant Shift `24` 와 §4.3 Multiplier 를 RTL Parameter 에 반영한다
- `test_vectors/case00~case02` 로 `tb/npu/` 회귀를 재실행하고 §5.2 checksum 과 bit-exact 비교 결과를 기록한다
- **이 전달물은 실제 파랑 마커 Label을 유지하면서 새 Target/Hard Negative Session과 Validation-only 선택을 반영한 v04 후보이다.** A 회귀가 통과한 뒤에만 v03을 대체한다

### C Event Window/Polarity 영향

- 입력 계약(`64×64×2`, signed INT8, CHW, 실제값 `0~127`)은 바뀌지 않았다. C 의 Event Tensor 생성 경로는 수정할 것이 없다
- §8 실측상 heatmap score만으로 표적 유무를 가르기 어렵다. `INPUT_STAT` Event Count를 보조 조건으로 쓰는 방안은 **Change Request 후보**이며, A/C 승인 전에는 구현하지 않는다

### 공유 Interface 변경 요청

- 본 model_v04 전달물에는 없다. `target_valid = (score > SCORE_TH)` 계약과 포트·비트폭은 그대로다. Event Count 보조 판정은 필요 시 별도 Change Request로 올린다

### 필요한 승인

1. A: §5.2 checksum 기준 bit-exact 비교 PASS 여부 회신
2. A/C: §8 SCORE_TH 실측 접수 및 별도 Change Request 필요 여부 회신
3. 통합: `docs/integration_manifest.md` 의 B 버전을 `model_v04` / `weight_v04` / `golden_v04` / `testvec_v04` 로 갱신 (B 소유 경로가 아니라 직접 고치지 않았다)

## 8. Known Limitation·남은 작업

### 8.1 Dataset 품질 필터와 비교 범위

- 전체 1128 Sample에 active 0~8192, target positive >=0, target event >=0, target/active >=0.0, positive argmax 필수를 적용해 1128 Sample을 사용했다.
- Train/Validation/Test는 2893 / 1128 / 0이며, 촬영 Session metadata의 역할에 따라 Train/Validation/Test를 격리했다.
- 엄격 필터 Test Cell Accuracy는 NOT_EVALUATED다. v02의 전체 1280 Sample random split 수치와 모집단이 달라 직접적인 절대 비교에는 제한이 있다.

### 8.2 `SCORE_TH` 실측 — held-out 분리 한계 확인

학습에 사용하지 않은 `validation` Split의 표적 1128 Sample과 무표적 599 Sample을 전달물과 같은 INT8 정수 추론 경로로 측정했다.

| 구분 | Sample | Score 중앙값 | Score p90 | Score p99 |
| --- | ---: | ---: | ---: | ---: |
| 표적 있음 | 1128 | 21.0 | 45.0 | 70.7 |
| 표적 없음 | 599 | 0.0 | 0.0 | 0.0 |

- Held-out AUC는 `0.9991`로 0.5 무작위 수준보다도 낮다. 위치 정확도와 별개로, heatmap max score만으로는 현재 무표적 움직임을 안정적으로 분리하지 못한다.
- 무표적 p99 후보는 `0`지만, strict `>` 판정에서 이 값을 쓰면 TPR `0.9982`, FPR `0.0000`다. 기본값 0도 TPR `0.9982`, FPR `0.0000`다. Youden 진단 후보 `0`에서는 TPR `0.9982`, FPR `0.0000`다.
- 학습에 사용한 Sample까지 포함한 전체 수집분 진단 AUC는 `0.6093`다. Held-out과 차이가 커 촬영 구간별 Event 에너지 분포 이동이 있음을 보여준다.
- **가능성이 큰 요인.** v02는 무표적을 학습하지 않았고, 현재 데이터는 독립 촬영 Session 사이의 Event 에너지 분포 차이가 크다. 또한 bias 없는 ReLU CNN의 양의 동차성은 절대 score를 입력 크기에 민감하게 만든다. 어느 하나를 단일 원인으로 단정하지 않는다.
- **v04 보완.** Target Cell Event 품질 Gate와 촬영 Session Split을 적용했다. 1단계에서 전체 Conv1~4를 위치 Cross-Entropy 중심으로 학습하고, 2단계에서 위치 정확도를 보존하는 작은 score 규제 가중치 0.01을 적용했다. Train에만 D4를 사용했고 극성 교환은 사용하지 않았다.
- **결론과 제안.** `SCORE_TH` 는 기본값 `0` 을 유지한다. Event Count 보조 판정은 A/C가 별도 Change Request로 승인할 경우에만 적용한다. `SCORE_TH` 는 런타임 AXI 레지스터 값이므로 나중에 정책이 바뀌어도 Weight/Golden 재생성은 필요 없다.
- 실측 원본(저장소 참고 경로)은 `results/model_v04_score_th_calibration_report.md`와 `results/model_v04_score_th_calibration.json`이며, 본 ZIP에는 위 요약을 포함했다.
- 추가 개선 우선순위는 더 다양한 조도·배경의 독립 Session과 파란색이 아닌 Hard Negative 확충이다. 그 뒤에도 분리가 부족하면 `bias=False` 동결 해제나 표적 유무 분류 Head를 검토해야 하며, 이 구조 변경은 SPEC Change Request 없이 B 단독으로 적용하지 않는다.

### 8.3 Dataset 환경 의존

- Train 2개, Validation 1개, Test 0개의 독립 표적 Session과 quiet/motion으로 나눈 무표적 6개 Session에서 수집했다. 제조사 기본 자동 노출·화이트밸런스를 유지했으며, 새 조명·배경·마커로 바뀌면 정확도를 다시 측정해야 한다.

### 8.4 단일 표적 전제

- 공통 지침 §4 대로 단일 실연 표적 한 종류만 다룬다. 다중 표적·다중 클래스는 현재 인터페이스 범위가 아니다.

### 8.5 남은 작업

- A 의 `tb/npu/` bit-exact 비교 결과 회신 수령
- `docs/integration_manifest.md` B 버전 갱신 (소유자 경유)

## 9. 전달 체크리스트

- [x] `weights/` 실제 산출물과 checksum — §4.1
- [x] `test_vectors/` 공식 입력 — §5.1
- [x] Layer별 Golden bit-exact checksum — §5.2
- [x] `results/` Accuracy·Quantization 보고서 — §6
- [x] 재현 명령·환경·seed — §4.5 · §5.3
- [ ] `docs/integration_manifest.md` 버전 갱신 — B 소유 경로가 아니라 대기 중
- [ ] A NPU TB 비교 결과 또는 전달 요청 — §7 승인 1번 대기 중
