# B Handoff — Model·Quantization·Integer Golden

> 상태: **CANDIDATE — A 회귀 승인 대기 · `model_v03` / `weight_v03` / `golden_v03` / `testvec_v03`**
>
> 소유: B · 상위 권한: `docs/TEAM_COMMON_AI_INTEGRATION_SPEC.md`
>
> **이 문서는 `ai/export_b_delivery.py` 의 `build_handoff_markdown()` 이 생성한다.**
> 손으로 고치면 다음 export 때 지워지므로 생성기를 고친다.
> 확인하지 않은 값은 추정하지 않고 `PENDING` 으로 둔다.

## 1. Version

```text
MODEL          = model_v03
WEIGHT         = weight_v03
GOLDEN         = golden_v03
TEST_VECTOR    = testvec_v03
DATASET        = ai/dataset_samples_target_v03_strict (품질 사용 1664 / 전체 1664)
BASE_SPEC      = common_v1.5
SOURCE_CKPT    = weights/tiny_cnn_fp32_model_v03.pt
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

- Dataset 버전·출처: `ai/dataset_samples_target_v03_strict` — 전체 1664 Sample 중 Target Cell Positive Event 품질 필터를 통과한 1664 Sample 사용, 0 Sample 제외. 파랑 단색 마커를 사용하고 카메라 제조사 기본 자동 제어를 유지했으며, Train 3회와 독립 Validation/Test 재설치 Session으로 촬영했다
- Train/Validation/Test 분할: 1152 / 256 / 256 (촬영 Session 역할 고정 분할, 고정 seed `42`, 분할 기록은 `results/model_v03_split.json`)
- Label 생성 방식: **실제 표적 중심**. 색상 마커 Color/Blob 검출 (`ai/dataset.py` 의 `detect_target_marker`). 같은 순간의 표적 중심 좌표를 `8×8` One-hot Heatmap 으로 변환해 학습 Label 로 쓴다
- 실제 표적 중심 Label 확인: NPZ 의 `label_source` 가 전체 1664 Sample 전량 `TARGET_MARKER` 다. `validate_dataset_sample` 이 레이저 계열 `label_source` 를 거부하므로 금지된 Sample 의 학습 혼입은 기계적으로 차단된다
- 학습·평가 품질 기준: active Event `8~1200`, 정답 Cell Positive Event `>= 4`, 정답 Cell 전체 Event `>= 8`, target/active `>= 0.1`, Positive Energy Argmax 일치 `True`. 정답 위치의 Event 근거가 부족한 Sample은 저장·학습·평가에서 제외한다
- Laser 점을 학습 대상으로 사용하지 않았는지: **사용하지 않았다.** 레이저는 NPU 좌표를 따라가는 출력 장치다. `ai/dataset.py` 의 레이저 검출 경로 (`detect_red_laser` / `--mode laser`) 는 좌표 Mapping 진단 전용으로만 남아 있다
- `8×8` Cell 커버리지: 64/64 Cell 수집 완료
- 상세 근거(저장소 참고 경로): `handoff/B_TO_A_DATASET_LABEL_CONFIRM_001.md` §7 · 2026-08-22 규격 정정 (공통 지침 `v1.5` §4 / 개발 계획 §7.1·§7.2 / 역할 분담 `v1.6` §4.1)

### 3.1 재현성 지문

| 파일 | Bytes | sha256 |
| --- | ---: | --- |
| `weights/tiny_cnn_fp32_model_v03.pt` | 31835 | `7592abb6ee06a3b41650e8013aefc4f4dcfbb556d1fc3cc66e7e185ab627ff53` |
| `results/model_v03_split.json` | 132144 | `d631d434539a5eb9cb61ef3f6216ad5ccc0de4d58e141845af0c29f08f1232b0` |
| `results/model_v03_score_th_calibration.json` | 4810 | `d9a005c4db10b99549bac903be53156603bc1397d7a32c1761157e8a9573ff14` |
| `results/model_v03_int8_accuracy.json` | 712 | `0cc6c0ed8231746771d7b39d83fde8395d821f5e516d3350fe4890f1ad6efeee` |
| `results/model_v03_train_history.json` | 140454 | `3ee9a4a823740ffd6c8040fedeac360319d06668ed9be7bccf1a5e7ff851cf51` |
| `results/model_v03_latency.json` | 1038 | `0c0eb1568950c4678cf8e1c200227f3c4833f793d3b385773f52e1471c98aa04` |

## 4. Weight·Quantization

### 4.1 Weight 파일과 checksum

| 파일 | Bytes | sha256 |
| --- | ---: | --- |
| `weights/conv1_weight_int8.mem` | 432 | `7030b1ac3644dde0f9a13a7ac9eab94579d2895bda89c49c6e4e297b397630d6` |
| `weights/conv2_weight_int8.mem` | 3456 | `498edfa238409527ebcca9dfaac542a97dfb729fa9bcd837225b8b22eb96b32f` |
| `weights/conv3_weight_int8.mem` | 13824 | `d7028aab3d526d79eb657f447f2dd5158905c36e74f56080252d0ddd2b0b8c41` |
| `weights/conv4_weight_int8.mem` | 96 | `bf29e64426f9348dae5f7ee5a4c6926b7c11e830a00de946d3c6d38fb5aff740` |
| `weights/requant_M.mem` | 36 | `b7c15e95402511405ad23315f9893fcf199022400af5ec1a950e7c6c4ce39fbe` |
| `weights/scales.json` | 1957 | `7b8c809decd6d36cadf17bd6b28c9c6d682740e8c79f693f3d2460de3e1d33a7` |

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
| `conv1` | 0.007793675 | 0.026933788 | 38226 | 24 | `[0,127]` |
| `conv2` | 0.007820195 | 0.060079364 | 58818 | 24 | `[0,127]` |
| `conv3` | 0.006448395 | 0.231290156 | 28102 | 24 | `[0,127]` |
| `conv4` | 0.015865157 | 2.678351695 | 22985 | 24 | `[-128,127]` |

### 4.4 Rounding / Clamp

- 방식: 대칭 per-layer Weight Quantization + Calibration 기반 Activation Scale
- Rounding: `ties-away-from-zero`
- Requant: `(acc * M) >> 24` 뒤 위 표의 Clamp 적용
- Conv1~3 은 ReLU 라 하한이 `0`, Conv4 는 ReLU 가 없어 하한이 `-128` 이다

### 4.5 생성 명령과 random seed

```bash
# 1단계: 엄격 Session split + 위치 backbone 학습 (Test-blind)
./.venv/bin/python ai/train.py --dataset-dir ai/dataset_samples_target_v03_strict \
    --no-target-dir ai/no_target_samples_v03 --no-freeze-backbone \
    --split-strategy session --samples-per-cell 0 \
    --min-active-pixels 8 --max-active-pixels 1200 \
    --min-target-positive-pixels 4 --min-target-event-pixels 8 \
    --min-target-event-ratio 0.10 --require-target-positive-argmax \
    --loss hybrid --localization-weight 2 --score-weight 0 \
    --learning-rate 0.0002 --epochs 350 --patience 80 \
    --augment-train-d4 --no-evaluate-test \
    --output-model weights/strict_candidates/c5_pureloc_seed42.pt
# 2단계: 위치 정확도 보존 + 아주 작은 score 규제 (Test-blind)
./.venv/bin/python ai/train.py --dataset-dir ai/dataset_samples_target_v03_strict \
    --no-target-dir ai/no_target_samples_v03 --no-freeze-backbone \
    --split-strategy session --samples-per-cell 0 \
    --min-active-pixels 8 --max-active-pixels 1200 \
    --min-target-positive-pixels 4 --min-target-event-pixels 8 \
    --min-target-event-ratio 0.10 --require-target-positive-argmax \
    --init-checkpoint weights/strict_candidates/c5_pureloc_seed42.pt \
    --loss hybrid --localization-weight 2 --score-weight 0.01 \
    --learning-rate 0.00001 --epochs 200 --patience 80 \
    --augment-train-d4 --no-evaluate-test \
    --output-model weights/strict_candidates/c5_score_gentle.pt
# 후보 선택 후 strict_test를 1회만 열어 FP32/INT8 평가
./.venv/bin/python ai/eval_int8.py \
    --checkpoint weights/tiny_cnn_fp32_model_v03.pt \
    --dataset-dir ai/dataset_samples_target_v03_strict \
    --split-manifest results/model_v03_split.json --split test
./.venv/bin/python ai/calibrate_score_th.py --evaluation-split validation
./.venv/bin/python ai/export_b_delivery.py \
    --dataset-dir ai/dataset_samples_target_v03_strict
./.venv/bin/python ai/verify_b_delivery.py --archive results/b_deliver_v03.zip
```
FP32 학습 seed는 `42`, 선택 checkpoint의 best epoch는 `25`다. 현재 전달물은 고정된 model_v03 checkpoint에서 재생성한다.

## 5. Test Vector·Integer Golden

### 5.1 입력 Vector 파일과 checksum

| 파일 | Bytes | sha256 |
| --- | ---: | --- |
| `test_vectors/case00/input_event.hex` | 24576 | `051870e298e1c5e92822aa777e2c8530c2a5b48f7524b9d118ce5269bd74d6b7` |
| `test_vectors/case01/input_event.hex` | 24576 | `4f5408a7c247678cd03f493217437c1968bb59bc608c17328079911faecaf8d1` |
| `test_vectors/case02/input_event.hex` | 24576 | `05c6c9fbcd84d2088da6dda39a9c008b2b5db0d71fe0945fc10aee7a815b16df` |

### 5.2 Layer별 Golden 파일과 checksum

| 파일 | Bytes | sha256 |
| --- | ---: | --- |
| `test_vectors/case00/conv1_out.hex` | 24576 | `31fb9177abb6d1d02fdfb4927478ed3056d6c2a33532ef69ad484f64fa3e4e77` |
| `test_vectors/case00/conv2_out.hex` | 12288 | `dce76b0894027df5280bd686cc64a4421dc2581659c10e7488e9d6ee729534bb` |
| `test_vectors/case00/conv3_out.hex` | 6144 | `f52f2419a7ee6e95d4334c7bb81ee84254089340173fa90dfd7b21a022e49e2f` |
| `test_vectors/case00/conv4_out.hex` | 192 | `a354c514ce9fbe8a29d9a7eb1b69ab20b11a509b69509e47441b8180028c6829` |
| `test_vectors/case00/result_xy.txt` | 63 | `ee898c867ba4556eaea0fdbff25f9cc9e32cfcb113041936a87cdf6781fde7d2` |
| `test_vectors/case01/conv1_out.hex` | 24576 | `b01b99703ccc7b96e1796061c694c00c5d1c22cf6e1bb610634a3a0044fc686f` |
| `test_vectors/case01/conv2_out.hex` | 12288 | `d18bc9498ad660ae2a3f613e54fe89773278ac295af3f2d83af171e8b71ea708` |
| `test_vectors/case01/conv3_out.hex` | 6144 | `622c257f29c1f911660bc10edad08bc336ed40c02c428fedcd9f4c27ba4dadf0` |
| `test_vectors/case01/conv4_out.hex` | 192 | `6c850381397b36999de90e50f33408f13061b4e00dde58b46dd343f3bc085bea` |
| `test_vectors/case01/result_xy.txt` | 63 | `8069d931d0fb15343b43fce9a133c6571be9beb37de0714dd40d439536addc75` |
| `test_vectors/case02/conv1_out.hex` | 24576 | `05c6c9fbcd84d2088da6dda39a9c008b2b5db0d71fe0945fc10aee7a815b16df` |
| `test_vectors/case02/conv2_out.hex` | 12288 | `9b5ee346b05d90d1d624ecfcfb8a45471128a2734fd684cadee0f03a33439cc5` |
| `test_vectors/case02/conv3_out.hex` | 6144 | `66574729a2d31292bb89122c36f03893f93e797504cfea4f6d4616cd6e6fc402` |
| `test_vectors/case02/conv4_out.hex` | 192 | `c50718f4f11455951654fa9f73972527baa9ab61e411a89e381185d116c4d6f0` |
| `test_vectors/case02/result_xy.txt` | 61 | `0865f00e202fe7f4bf9e161beb7e32b007d9b8fb3254b9b5d9ce8c24cdb16f0b` |

Golden Tensor 는 입력 Vector 와 같은 `test_vectors/caseNN/` 에 둔다. 중복 사본은 만들지 않고 이 checksum 표를 bit-exact 기준으로 사용한다.

### 5.3 재현 명령

```bash
./.venv/bin/python ai/export_b_delivery.py \
    --checkpoint weights/tiny_cnn_fp32_model_v03.pt \
    --dataset-dir ai/dataset_samples_target_v03_strict \
    --split-manifest results/model_v03_split.json
```

정수 추론 경로 `run_integer_inference()` 는 결정론적이라 같은 checkpoint 에서 항상 같은 byte 가 나온다. 위 checksum 이 재현 판정 기준이다.

### 5.4 Argmax / `target_valid` 판정 결과

| Case | 출처 | Heatmap (x, y) | Target (x, y) | Score | `target_valid` (`SCORE_TH=0`) |
| --- | --- | --- | --- | ---: | --- |
| `case00` | `ai/dataset_samples_target_v03_strict/sample_001438.npz` | (4, 3) | (36, 28) | 8 | `true` |
| `case01` | `synthetic_boundary_corner` | (0, 0) | (4, 4) | 126 | `true` |
| `case02` | `synthetic_zero_input` | (0, 0) | (4, 4) | 0 | `false` |

- `case00`: 실제 Dataset Sample. 출처 `ai/dataset_samples_target_v03_strict/sample_001438.npz`
- `case01`: `synthetic_boundary_corner` — 결정론적 합성 경계 텐서다. 실제 Dataset Sample 이 아니다. y=0 / y=63 / x=0 / x=63 네 변 512 픽셀이 전부 0 이 아니고 네 모서리는 127 이라서, pad=1 경계 처리가 틀리면 이 벡터에서 결과가 어긋난다
- `case01` 의 표적은 Heatmap 모서리 셀 `(0,0)` 이다 (최대값 126, 동점 1개, 2등과 격차 106). `docs/B_TO_A_DELIVERY_SPEC.md` §5-3 의 "표적이 모서리" 규정과 일치한다
- `case02`: `synthetic_zero_input` — 전 0 입력. max score `0` 라 `SCORE_TH=0` 에서 `target_valid=false` 다

## 6. 품질·성능

| 항목 | 결과 | 환경·명령 |
|---|---:|---|
| Validation Cell Accuracy | 0.9922 | `ai/train.py` best epoch 25 |
| Validation Target Mean MAE | 0.031 px | 같은 실행 |
| Test Cell Accuracy | 0.9844 | 같은 실행 |
| Test Target Mean MAE | 0.219 px | 같은 실행 |
| FP32 Cell Accuracy | 0.9844 | `ai/eval_int8.py` · `test` split 256 Sample |
| FP32 Target Mean MAE | 0.219 px | 같은 실행 |
| INT8 Cell Accuracy | **0.9766** | 전달물 Golden 과 동일한 정수 추론 경로 |
| INT8 Target Mean MAE | **0.359 px** | 같은 실행 |
| FP32↔INT8 Cell Accuracy 차 | -0.0078 | Test 256 Sample 기준 |
| FP32↔INT8 Target MAE 차 | +0.141 px | MAE 는 작을수록 좋다 |
| FP32↔INT8 예측 Cell 일치율 | 0.9844 | 같은 Cell 을 고른 비율 |
| CPU FP32 Latency | 0.302 ms median / 0.375 ms p90 | PyTorch CPU eager, n=100 |
| CPU INT8 Golden Latency | 0.690 ms median / 0.771 ms p90 | Python/Numpy reference; 최적화 커널이 아님 |

- FP32/INT8 차이는 같은 held-out Test Split에서 실측했다.
- CPU latency는 동일 입력의 warmup 후 반복 실측이며, INT8은 RTL 정확성을 위한 Python Golden 기준이지 NPU 성능이 아니다.
- 원본 수치(저장소 참고 경로): `results/model_v03_int8_accuracy.json` · `results/model_v03_fp32_accuracy_report.md`

## 7. A/C 영향과 승인 요청

### A 가 적용해야 할 파일·Parameter

- `weights/*.mem` 4 개와 `weights/requant_M.mem`, `weights/scales.json` 을 `weight_v03` 로 교체한다
- Requant Shift `24` 와 §4.3 Multiplier 를 RTL Parameter 에 반영한다
- `test_vectors/case00~case02` 로 `tb/npu/` 회귀를 재실행하고 §5.2 checksum 과 bit-exact 비교 결과를 기록한다
- **이 전달물은 v02의 실제 표적 Label을 유지하면서 Target-Event 정렬 필터와 무표적 fine-tuning을 추가한 v03 후보이다.** A 회귀가 통과한 뒤에만 v02를 대체한다

### C Event Window/Polarity 영향

- 입력 계약(`64×64×2`, signed INT8, CHW, 실제값 `0~127`)은 바뀌지 않았다. C 의 Event Tensor 생성 경로는 수정할 것이 없다
- §8 실측상 heatmap score만으로 표적 유무를 가르기 어렵다. `INPUT_STAT` Event Count를 보조 조건으로 쓰는 방안은 **Change Request 후보**이며, A/C 승인 전에는 구현하지 않는다

### 공유 Interface 변경 요청

- 본 model_v03 전달물에는 없다. `target_valid = (score > SCORE_TH)` 계약과 포트·비트폭은 그대로다. Event Count 보조 판정은 필요 시 별도 Change Request로 올린다

### 필요한 승인

1. A: §5.2 checksum 기준 bit-exact 비교 PASS 여부 회신
2. A/C: §8 SCORE_TH 실측 접수 및 별도 Change Request 필요 여부 회신
3. 통합: `docs/integration_manifest.md` 의 B 버전을 `model_v03` / `weight_v03` / `golden_v03` / `testvec_v03` 로 갱신 (B 소유 경로가 아니라 직접 고치지 않았다)

## 8. Known Limitation·남은 작업

### 8.1 Dataset 품질 필터와 비교 범위

- 전체 1664 Sample에 active 8~1200, target positive >=4, target event >=8, target/active >=0.1, positive argmax 필수를 적용해 1664 Sample을 사용했다.
- Train/Validation/Test는 1152 / 256 / 256이며, 촬영 Session metadata의 역할에 따라 Train/Validation/Test를 격리했다.
- 엄격 필터 Test Cell Accuracy는 0.9844다. v02의 전체 1280 Sample random split 수치와 모집단이 달라 직접적인 절대 비교에는 제한이 있다.

### 8.2 `SCORE_TH` 실측 — held-out 분리 한계 확인

학습에 사용하지 않은 `validation` Split의 표적 256 Sample과 무표적 100 Sample을 전달물과 같은 INT8 정수 추론 경로로 측정했다.

| 구분 | Sample | Score 중앙값 | Score p90 | Score p99 |
| --- | ---: | ---: | ---: | ---: |
| 표적 있음 | 256 | 13.0 | 27.5 | 74.9 |
| 표적 없음 | 100 | 40.5 | 88.2 | 127.0 |

- Held-out AUC는 `0.2972`로 0.5 무작위 수준보다도 낮다. 위치 정확도와 별개로, heatmap max score만으로는 현재 무표적 움직임을 안정적으로 분리하지 못한다.
- 무표적 p99 후보는 `127`지만, strict `>` 판정에서 이 값을 쓰면 TPR `0.0000`, FPR `0.0000`다. 기본값 0도 TPR `1.0000`, FPR `0.8000`다. Youden 진단 후보 `1`에서는 TPR `1.0000`, FPR `0.7900`다.
- 학습에 사용한 Sample까지 포함한 전체 수집분 진단 AUC는 `0.2742`다. Held-out과 차이가 커 촬영 구간별 Event 에너지 분포 이동이 있음을 보여준다.
- **가능성이 큰 요인.** v02는 무표적을 학습하지 않았고, 현재 데이터는 독립 촬영 Session 사이의 Event 에너지 분포 차이가 크다. 또한 bias 없는 ReLU CNN의 양의 동차성은 절대 score를 입력 크기에 민감하게 만든다. 어느 하나를 단일 원인으로 단정하지 않는다.
- **v03 보완.** Target Cell Event 품질 Gate와 촬영 Session Split을 적용했다. 1단계에서 전체 Conv1~4를 위치 Cross-Entropy 중심으로 학습하고, 2단계에서 위치 정확도를 보존하는 작은 score 규제 가중치 0.01을 적용했다. Train에만 D4를 사용했고 극성 교환은 사용하지 않았다.
- **결론과 제안.** `SCORE_TH` 는 기본값 `0` 을 유지한다. Event Count 보조 판정은 A/C가 별도 Change Request로 승인할 경우에만 적용한다. `SCORE_TH` 는 런타임 AXI 레지스터 값이므로 나중에 정책이 바뀌어도 Weight/Golden 재생성은 필요 없다.
- 실측 원본(저장소 참고 경로)은 `results/model_v03_score_th_calibration_report.md`와 `results/model_v03_score_th_calibration.json`이며, 본 ZIP에는 위 요약을 포함했다.
- 추가 개선 우선순위는 더 다양한 조도·배경의 독립 Session과 파란색이 아닌 Hard Negative 확충이다. 그 뒤에도 분리가 부족하면 `bias=False` 동결 해제나 표적 유무 분류 Head를 검토해야 하며, 이 구조 변경은 SPEC Change Request 없이 B 단독으로 적용하지 않는다.

### 8.3 Dataset 환경 의존

- Train 3개, Validation 1개, Test 1개의 독립 표적 Session과 quiet/motion으로 나눈 무표적 6개 Session에서 수집했다. 제조사 기본 자동 노출·화이트밸런스를 유지했으며, 새 조명·배경·마커로 바뀌면 정확도를 다시 측정해야 한다.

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
