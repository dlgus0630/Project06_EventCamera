# B_TO_A_DATASET_LABEL_CONFIRM_001

| 항목 | 내용 |
| --- | --- |
| 문서 ID | `B_TO_A_DATASET_LABEL_CONFIRM_001` |
| 작성 | B (CNN / Quantization / Integer Golden Model) |
| 수신 | A (NPU RTL / SoC / 통합) |
| 작성일 | 2026-08-23 |
| 개정일 | 2026-08-24 — 실제 표적 Dataset 수집 완료 및 FP32 재학습 결과 반영 (§7 신설, §8·§9 갱신) |
| 회신 대상 | `change_log.md` 2026-08-22 이슈 정정 항목 "A · **B 확인 필요**" |
| 근거 문서 | `TEAM_COMMON_AI_INTEGRATION_SPEC.md` v1.5 §4 / `NPU_DEVELOPMENT_PLAN.md` §7.1·§7.2 / `TEAM_ROLE_PLAN.md` v1.6 §4.1 |

> **2026-08-25 최종 상태 주의:** §5~§9는 A의 v02 진행 승인 이전에 작성된 경과
> 기록이다. 이후 `A_TO_B_V02_PROCEED_APPROVAL_001`에 따라 실제 표적 Dataset 기반
> v02 INT8/Golden 재생성 후 Dataset 정렬 필터와 무표적 fine-tuning을 적용한 v03
> 후보를 생성했다. 현재 전달 상태는 `B_MODEL_HANDOFF.md`와
> `results/b_delivery_manifest.json`을 정본으로 사용한다.

---

## 1. 확인 대상

2026-08-22 이슈 정정은 다음을 **금지**했다.

```
[금지]  레이저 점만 화면에서 움직임
       → 같은 영상의 Frame Difference를 CNN 입력으로 사용
       → 검출한 레이저 좌표를 정답 Label로 사용
```

사유: CNN이 실제 물체가 아니라 레이저 점의 움직임을 학습하게 된다.

정정된 계약은 다음과 같다.

```
CNN 입력   = 실제 추적 표적의 움직임이 포함된 64×64×2 Event Tensor
학습 Label = 같은 순간의 실제 표적 중심 좌표 → 8×8 One-hot Heatmap
Laser      = NPU 좌표를 따라가는 출력 장치 (학습·검출 대상 아님)
```

## 2. B 확인 결과

**정정을 수용한다.** 지적은 타당하다. 기존 방식에서는 CNN 입력 Event Tensor의 움직임 성분과 Label 좌표가 **동일한 레이저 점 하나**에서 나왔으므로, 모델은 실제 표적의 형상·운동을 학습할 수 없었다.

`ai/dataset.py`를 정정에 맞게 수정 완료했다. 아래 §3~§5는 그 근거다.

## 3. 코드 변경 내역

전부 `ai/dataset.py` 한 파일이며, B 소유 범위(공통 지침 §5.2) 밖의 파일은 수정하지 않았다.

### 3-1. 실제 표적(색상 마커) 검출기 신설

| 대상 | 행 |
| --- | --- |
| `class TargetDetection` | 74 |
| `def build_target_marker_mask` | 407 |
| `def detect_target_marker` | 452 |

레이저 검출기와의 결정적 차이:

- **명도 포화 요구 제거** — 레이저는 `value >= 220`·`red >= 220`을 요구했으나, 실물 마커는 자기발광체가 아니므로 `value_minimum` 기본 60
- **면적 범위 확대** — 레이저 2~300px → 마커 100~20000px. 이 하한이 **레이저 크기의 점을 표적으로 오인하지 않게 하는 장치**다
- **Hue 범위 인자화 + wrap-around 지원** — `hue_low > hue_high`이면 빨강처럼 0/180을 걸치는 범위로 해석한다. 팀이 마커 색을 확정하면 CLI 인자만 바꾸면 된다
- **후보 선택 기준 변경** — 레이저는 밝기 점수 최댓값, 마커는 **최대 blob**

### 3-2. 수집 경로 전환

`run_collect_mode`가 `detect_target_marker`를 호출한다 (행 1673). `run_collect_no_target_mode`도 동일. 두 함수 모두 `detect_red_laser`를 **호출하지 않는다** (§4-3에서 실행 검증).

**동결 항목은 재사용했고 손대지 않았다** — 좌표 Mapping(`map_source_to_label`), One-hot 생성(`build_one_hot_heatmap`), Event Tensor 생성(`build_event_tensor`), 8×8 분포 집계, 품질 필터. 바뀐 것은 **무엇을 검출하는가**뿐이다.

### 3-3. 레이저 경로는 삭제하지 않고 진단 전용으로 격하

정정 문서가 "진단용 코드로만 취급"이라고 했으므로 제거하지 않았다.

| 대상 | 행 |
| --- | --- |
| `build_red_laser_mask` docstring `[진단 전용]` | 241 |
| `detect_red_laser` docstring `[진단 전용]` | 290 |
| `run_laser_preview` docstring / 실행 시 경고 출력 | 1396 / 1401 |
| `--red-*`, `--laser-*` CLI help `진단용 --mode laser 전용` | 2361~2385 |

### 3-4. Label 출처 기록 및 기계적 차단

| 대상 | 행 |
| --- | --- |
| `LABEL_SOURCE_TARGET_MARKER = "TARGET_MARKER"` | 48 |
| `REJECTED_LABEL_SOURCES = {"RED_LASER", "LASER", "RED_LASER_DOT"}` | 50 |
| NPZ 저장 시 `label_source` 기록 | 777 |
| `validate_dataset_sample`의 레이저 Label 거부 | 1098 |

문서상의 약속이 아니라 **코드가 거부한다.** 금지된 방식으로 만든 Sample은 저장 단계와 검증 단계 양쪽에서 막히므로, 최종 학습 Dataset에 섞여 들어갈 수 없다.

## 4. 실행 검증 결과

### 4-1. 자체 검증 14/14 통과 (exit 0)

`python ai/dataset.py --mode self-test` — 기존 항목 전부 유지, 신규 4개 추가.

```
실제 표적(색상 마커) 중심 검출 자체 검증 통과
레이저 크기 점을 표적으로 오인하지 않음 자체 검증 통과
Hue wrap-around 색 범위 자체 검증 통과
label_source 출처 기록 및 레이저 Label 거부 자체 검증 통과
```

### 4-2. 우회 시도 차단 확인

자체 검증과 별개로, `save_dataset_sample`를 **우회해 손으로 조작한 NPZ**를 만들어 검증기에 넣었다.

```
save  거부: label_source=RED_LASER / LASER / RED_LASER_DOT → 레이저 전용 오류
save  거부: 그 외 임의 값 → "label_source는 TARGET_MARKER만 허용합니다"
validate 거부: 저장 경로를 우회해 위조한 NPZ
  → "레이저 기반 Label Sample은 사용할 수 없습니다: label_source=RED_LASER."
validate 통과: label_source=TARGET_MARKER 정상 Sample
```

### 4-3. 수집 경로에 레이저 검출기 미사용

```
run_collect_mode            detect_target_marker=True   detect_red_laser=False
run_collect_no_target_mode  detect_target_marker=True   detect_red_laser=False
```

## 5. 현재 전달물의 상태 — A가 반드시 알아야 할 사항

**현재 `weights/*.mem`, `weights/scales.json`, `test_vectors/case00~02/`는 2026-08-22 정정 이전의 Red Laser Label Dataset으로 학습·calibration된 체크포인트에서 생성된 것이다.**

| 관점 | 판단 |
| --- | --- |
| A의 bit-exact 검증 (Golden == RTL) | **그대로 유효하다.** A는 수치 일치만 확인하며, 가중치가 어떤 Dataset에서 나왔는지는 비트 일치 여부에 영향을 주지 않는다 |
| 모델 정확도 | **최종본이 아니다.** 실제 표적 Dataset으로 재학습해야 한다 |

`weights/tiny_cnn_fp32_model_v02.pt`도 동일하게 레이저 Label 학습분이므로 최종본이 아니다.

**따라서 A는 현재 전달물로 RTL 검증을 계속 진행해도 된다.** 재학습 후 값이 바뀌면 공통 지침 §13 Version Lock에 따라 `model` / `weight` / `golden` / `testvec` 네 가지를 **함께** `v02`로 올려 재전달하고, 그때 A는 Golden 재비교만 하면 된다.

## 6. 불변 확인

이번 수정으로 다음은 **하나도 바뀌지 않았다.** 재검증 불필요.

- Event Tensor `64×64×2` (ch0=Positive, ch1=Negative), CHW `addr = (c<<12)|(y<<6)|x`
- Heatmap `8×8` `[Y][X]` One-hot, `target = cell*8+4`
- 좌표 Mapping, Argmax FIRST_MAX, 양자화 규칙(OIHW / Cross-Correlation / bias=False / SHIFT=24 / ties-away-from-zero / clamp)
- NPU RTL 및 A→C 인터페이스
- 공통 지침 버전 `common_v1.5` (이슈 정정은 버전을 올리지 않았으므로 B가 임의로 올리지 않았다)

**파일 단위 확인 (2026-08-24 기준, sha256 실측 대조):**

`weights/` 및 `test_vectors/` 27개 파일 중 **A가 검증에 쓰는 전달물 26개는 전부 불변**이다.

| 대상 | 상태 |
| --- | --- |
| `weights/conv1~4_weight_int8.mem` | **불변** |
| `weights/requant_M.mem`, `weights/scales.json` | **불변** |
| `test_vectors/case00~02/` (18개 파일) | **불변** |
| `weights/tiny_cnn_fp32_model_v01.pt`, `v01_exp01.pt` | **불변** |
| `weights/tiny_cnn_fp32_model_v02.pt` | **변경됨** — §7-3 재학습이 덮어썼다 |

`v02.pt`가 바뀐 것은 의도된 것이다. 종전 `v02.pt`는 레이저 Label Dataset 학습분이었고, 이제 실제 표적 Label Dataset 학습분으로 교체되었다. **이 `.pt`는 A에게 전달되는 파일이 아니며, A가 비교에 쓰는 `.mem` / `test_vectors`는 아직 v01 그대로다.** 즉 A의 진행 중인 RTL 비교에는 영향이 없다.

## 7. 실제 표적 Dataset 수집 및 재학습 결과 (2026-08-24 완료)

### 7-1. 수집 결과

| 항목 | 값 |
| --- | --- |
| 총 Sample 수 | **1280** (검증 오류 0) |
| 8×8 Cell 커버리지 | **64/64 완료**, 각 Cell 20장, 미수집 0 |
| `label_source` | 전량 `TARGET_MARKER` (레이저 Label 0건) |
| 촬영 환경 | 흰색 폼보드 고정 배경, 색상 마커 단독 이동 |

**Label 생성 방식:** **파랑 단색** 마커를 `detect_target_marker`로 검출하고, 그 중심 좌표를 동결된 좌표 Mapping으로 8×8 One-hot Heatmap에 변환했다. 확정 검출 인자는 다음과 같다.

```
--target-hue-low 88 --target-hue-high 118
--target-sat-min 105 --target-val-min 60 --target-min-area 400
```

Hue 범위 88~118은 청록(Hue 98)까지 포함하는 폭이다. 당초 마커 크기를 키우려고 파랑과 청록을 함께 붙일 계획이었으나, **실제 촬영에서 청록이 안정적으로 검출되지 않아 제외하고 파랑(Hue 103, 채도 176) 단색으로 수집했다.** 결과적으로 Label은 전량 파랑 단색 마커에서 생성되었다.

정지 프레임 실측에서 청록의 채도는 144로 `--target-sat-min 105`를 넘었으므로, 미검출 원인은 임계값이 아니라 촬영 중 조건(마커 면적·각도·국부 조명) 쪽으로 보이나 **원인을 특정하지는 못했다.** Hue 상한을 118로 유지한 것은 파랑 마커의 Hue 변동 여유를 두기 위함이며, 청록을 다시 쓰려면 재실측이 필요하다.

기존에 "마커 색·크기 미확정"으로 남아 있던 항목은 이로써 해소되었다.

### 7-2. Label 정렬 품질 (실측)

Label 좌표가 실제 움직임과 일치하는지 자체 측정한 값이다.

| 항목 | 값 |
| --- | --- |
| Label Cell ↔ 이벤트 무게중심 Cell 거리 (중앙값) | **1.00 Cell** |
| 같은 Cell 적중 | 31.5% |
| 1 Cell 이내 | 63.8% |
| 2 Cell 이내 | 80.9% |
| 평균 오프셋 | x +0.21 / y +0.57 Cell |
| 참고: 8×8에서 무작위 두 점의 평균 거리 | 4.14 Cell |

수집 도중 초기 데이터에서 라벨-움직임 거리가 3.00 Cell로 나온 구간이 있었고, 원인(촬영 장비가 마커보다 강한 이벤트를 발생)을 제거한 뒤 재수집했다. 최종 1280장은 위 수치다.

### 7-3. FP32 재학습 결과 (실측)

| 항목 | 값 |
| --- | --- |
| Split | Train 768 / Validation 256 / Test 256 |
| Parameters | 5936 (동결 구조 그대로, bias 없음) |
| **Test Accuracy** | **0.6758** |
| **Test Target MAE** | **3.53 px** (64px Tensor 기준 ≈ 0.44 Cell) |
| Validation Accuracy / MAE | 0.7344 / 2.98 px |
| Best Epoch | 97 |
| 참고: 64-class 무작위 Accuracy | 0.0156 |
| 산출물 | `weights/tiny_cnn_fp32_model_v02.pt`, `results/model_v02_fp32_accuracy_report.md` |

Train Accuracy 0.93 대비 Validation 0.73으로 약 20%p 과적합 격차가 있다. 숨기지 않고 기재한다.

Latency / FPS / Speedup / Resource / Sparsity는 **측정하지 않았으므로 기재하지 않는다** (공통 지침 §0-12, §35).

## 8. 남은 작업 (B)

| 항목 | 상태 | 비고 |
| --- | --- | --- |
| 실제 표적 Dataset 수집 | **완료** | §7-1 |
| FP32 재학습 | **완료** | §7-3 |
| INT8 양자화 → Golden 재생성 → v02 재전달 | **대기 (A 일정 확인 필요)** | §9-2 참조 |
| `SCORE_TH` 실측 | **TBD** | 무표적 프레임 수집 후 `ai/calibrate_score_th.py`. A 질의 #2에 대한 회신은 그때 |
| CPU FP32/INT8 Baseline | **TBD** | 미측정값은 공통 지침 §0-12에 따라 기재하지 않는다 |

## 9. A에게 요청

1. `change_log.md` 2026-08-22 이슈 정정 항목의 "B 확인 필요" 체크박스를 이 문서를 근거로 처리해 주기 바란다. (공통 지침 §5.4에 따라 B는 공유 규격 파일을 단독 수정하지 않는다.)

2. **v02 전달물 교체 시점을 알려주기 바란다.** §7-3의 FP32 모델을 INT8 양자화하면 다음 파일이 **전부 교체**된다.

   ```
   weights/conv1~4_weight_int8.mem
   weights/requant_M.mem, weights/scales.json
   test_vectors/case00~02/ (18개 파일)
   ```

   §13 Version Lock에 따라 `model` / `weight` / `golden` / `testvec` 네 가지를 **함께** `v02`로 올려야 하므로 부분 교체는 불가능하다. A가 현재 v01 전달물로 RTL 비교를 진행 중이라면 그 도중에 기준이 바뀌므로, **A가 준비되었다고 알려주면 그때 재생성**하겠다. 그때까지 현재 v01 전달물은 그대로 유지한다 (§5, §6 참조).
