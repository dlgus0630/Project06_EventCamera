# B → A Freeze 승인 회신 #001

| 항목 | 내용 |
|---|---|
| 문서 ID | `B_TO_A_FREEZE_APPROVAL_001` |
| 대상 요청서 | `docs/freeze/D3_FREEZE_REQUEST_A_001.md` (A → B/C, #001) |
| 회신 주체 | B (CNN / Quantization / Integer Golden Model) |
| 판정 | **5개 항목 전부 승인. 수정 요청 없음.** |
| 근거 산출물 | `weights/scales.json`, `ai/export_b_delivery.py`, `ai/train.py`, `test_vectors/case00..02/` |
| Base Spec | `common_v1.5` |
| 작성일 | 2026-08-22 |

> **2026-08-27 v03 정정:** 이 문서는 Freeze 승인 당시의 `v01` 수치 기록이다.
> CNN 규칙 승인 자체는 계속 유효하지만, §1-2의 case 결과와 §2·§4·§5의 수치/상태는
> 이후 강화 Dataset과 추가 학습으로 생성한
> `model_v03 / weight_v03 / golden_v03 / testvec_v03` 통합본으로 대체됐다. 현재값은
> `B_MODEL_HANDOFF.md`, `weights/scales.json`, `results/model_v03_score_th_calibration_report.md`를
> 정본으로 사용한다. A가 RTL·CPU 양쪽에서 확인한 현재 case00/01/02 score는
> `8 / 126 / 0`이며 Multiplier는 `38226 / 58818 / 28102 / 22985`이다.

아래 근거는 전부 B 저장소의 현재 파일을 직접 열어 확인한 것이다. 인용한 줄 번호는 이 문서 작성 시점 기준이다.

---

## 1. 항목별 판정

### 1-1. Tensor Memory Order = CHW — 승인

이미 그대로 구현돼 있다. 별도 변경 없음.

| 근거 | 위치 | 내용 |
|---|---|---|
| 메타데이터 | `weights/scales.json:12` | `"tensor_order": "CHW"` |
| Golden 덤프 | `ai/export_b_delivery.py:639` (case00) | `np.transpose(input_tensor_hwc, (2, 0, 1))` |
| Golden 덤프 | `ai/export_b_delivery.py:653` (case01) | `np.transpose(boundary_input, (2, 0, 1))` |
| Golden 덤프 | `ai/export_b_delivery.py:666` (case02) | `np.transpose(zero_input, (2, 0, 1))` |
| 추론 경로 | `ai/export_b_delivery.py:336` | `current = np.transpose(input_tensor_hwc, (2, 0, 1))` |

B 내부 NPZ 저장 형식은 `HWC_LOGICAL_ONLY`(논리 표기)지만, **A/C로 나가는 `input_event.hex`는 전부 위 transpose를 거쳐 CHW로 덤프**된다. 두 표기가 섞이지 않는다.

주소식 `addr = (c << 12) + (y << 6) + x` 와의 일치는 §1-5에서 함께 확인했다.

### 1-2. Conv Padding = 1 / 1 / 1 / 0 — 승인

| Layer | `scales.json` `pad` | 줄 | `nn.Conv2d(padding=)` | 줄 |
|---|---:|---|---:|---|
| `conv1` | `1` | `weights/scales.json:21` | `1` | `ai/train.py:74-81` |
| `conv2` | `1` | `weights/scales.json:40` | `1` | `ai/train.py:82-89` |
| `conv3` | `1` | `weights/scales.json:59` | `1` | `ai/train.py:90-97` |
| `conv4` | `0` | `weights/scales.json:78` | `0` | `ai/train.py:98-105` |

Padding은 **대칭 zero-pad**다. `F.conv2d(..., padding=1)` 을 그대로 쓰며 (`ai/export_b_delivery.py:304-310`), 좌우/상하에 동일하게 1이 붙는다.

출력 형상 64 → 32 → 16 → 8 이 실제 덤프 줄 수와 일치하는 것을 실측으로 확인했다.

| 파일 | 형상 | 기대 줄 수 | 실측 줄 수 |
|---|---|---:|---:|
| `input_event.hex` | `2×64×64` | 8192 | 8192 |
| `conv1_out.hex` | `8×32×32` | 8192 | 8192 |
| `conv2_out.hex` | `16×16×16` | 4096 | 4096 |
| `conv3_out.hex` | `32×8×8` | 2048 | 2048 |
| `conv4_out.hex` | `1×8×8` | 64 | 64 |

case00 / case01 / case02 세 벡터 모두 위 값과 정확히 일치한다.

#### case01을 실제 경계 검증 벡터로 교체했음 (A에게 알림)

A의 `B_TO_A_DELIVERY_SPEC.md` §5-3이 `case01`을 "표적이 모서리 (padding 경계 검증용)"로 지정했으나, **기존 case01은 그 역할을 못 하고 있었다.** 실측 결과다.

```
현재 Dataset 26개 실제 샘플의 경계 픽셀(y=0, y=63, x=0, x=63) 중
0이 아닌 픽셀 개수 합계 : 0
```

경계가 전부 0이면 pad=1 구현과 pad=0 구현의 결과가 같아져 검증이 성립하지 않는다. 이를 확인하려고 **경계에서만 달라지는 버그**(zero-pad를 replicate-pad로 잘못 구현한 경우, 출력 형상은 동일)를 주입해 정수 파이프라인 전체를 돌려 비교했다.

```
zero-pad(정답) vs replicate-pad(버그), INT8 최종 출력 기준

  실제 샘플 26개              : 26개 중 0개만 검출  -> 전부 버그를 못 잡음
  신규 합성 case01            : conv1_out 280/8192, conv2_out 418/4096,
                                conv3_out 331/2048, conv4_out  15/64
                                result_xy.txt 자체가 (0,0) -> (1,1) 로 바뀜
```

즉 신규 case01은 **최종 `result_xy.txt`가 달라지는 수준까지 버그를 드러낸다.** 실제 샘플로는 도달할 수 없는 검출력이다.

그래서 `case01`을 **결정론적 합성 경계 텐서**로 교체했다 (`build_boundary_case_tensor()`, `ai/export_b_delivery.py:114-186`). `case02`가 이미 `synthetic_zero_input` 합성 벡터이므로 방식 자체는 기존 규격 범위 안이다.

- 네 변(`y=0`, `y=63`, `x=0`, `x=63`) 전부 0이 아님 — 채널별 64/64, **합계 512/512** 확인
- 네 모서리 `(0,0) (0,63) (63,0) (63,63)` = `127`
- 값 범위 `0~127` (§9.1 Event Count saturation 준수, 음수 없음)
- 두 polarity 채널 패턴 상이 (채널 뒤바뀜 버그 검출용)
- 난수 미사용. 순수 산술식이라 재실행해도 바이트 동일
- **표적은 Heatmap 모서리 셀 `(0,0)`** — `B_TO_A_DELIVERY_SPEC.md` §5-3의 "표적이 모서리" 규정과 정확히 일치

표적을 모서리 셀에 두면서 경계 커버리지를 함께 지키려고, **변 자극의 진폭을 낮추고(1~12) 좌상단 셀의 blob을 127로 강하게** 줬다. pad 버그 검출력은 경계가 *0이 아닌지*에만 달려 있고 경계값의 *크기*와는 무관하므로, 진폭을 낮춰도 검출력은 떨어지지 않는다 (conv1 accumulator 기준 지표 504/8192로 진폭과 무관하게 동일).

결과 Heatmap에서 `(0,0)`은 **단독 최대값**이다. 동점에 기대지 않는다.

```
case01 Heatmap 8x8 (행=y, 열=x)
      x0   x1   x2   x3   x4   x5   x6   x7
  y0  81   56   61   47   46   61   47   59
  y1  25   50    0    0    0    0    0   16
  y2  15    0    0    0    0    0    0   11
  y3  11    0    0    0    0    0    0   12
  y4   9    0    0    0    0    0    0   16
  y5  15    0    0    0    0    0    0   11
  y6  11    0    0    0    0    0    0   12
  y7  18    6    7    2    6    7    2   36

  1등 (0,0) = 81 / 2등 (x=2,y=0) = 61 / 격차 20
```

```
test_vectors/case01/result_xy.txt
heatmap_x 0
heatmap_y 0
target_x 4
target_y 4
target_score 81
```

`case00`(중앙 근처 실제 샘플)과 `case02`(zero-input)의 역할·생성 방식은 그대로다. Manifest와 Handoff에는 합성임을 `synthetic_boundary_corner`로 정직하게 기록했다. **Weight 4개 파일과 `requant_M.mem`은 교체 전후 sha256 바이트 동일**이므로 A쪽 회귀에 영향 없다.

### 1-3. Argmax Tie-Break = FIRST_MAX, strict `>` — 승인

```python
# ai/export_b_delivery.py:354-358
heatmap = conv4_output.reshape(HEATMAP_HEIGHT, HEATMAP_WIDTH)
flat_index = int(np.argmax(heatmap.reshape(-1)))
heatmap_y, heatmap_x = divmod(flat_index, HEATMAP_WIDTH)
target_x = heatmap_x * HEATMAP_CELL_SIZE + HEATMAP_CELL_SIZE // 2
target_y = heatmap_y * HEATMAP_CELL_SIZE + HEATMAP_CELL_SIZE // 2
```

`np.argmax(heatmap.reshape(-1))` 는 raster 순서(`y` major, `x` minor)로 훑어 **가장 먼저 나온 최대값의 index**를 준다. 동점이면 앞선 index가 이긴다. 이는 RTL에서 strict `>` 비교로 누적 갱신하는 것과 동일하다 (`>=` 면 LAST_MAX가 되어 불일치하니 A/C는 반드시 `>`).

`np.where` 계열이나 axis 조합은 쓰지 않는다.

### 1-4. `target_valid = (score > SCORE_TH)`, 기본 `SCORE_TH = 0` — 승인

판정 자체는 A/C(후단)에서 수행하고 B는 `target_score`를 그대로 넘긴다. 기본값 `0`에 동의한다.

`case02`(zero-input, 표적 없는 프레임)의 실측 골든이 기본 임계값의 근거다.

```
test_vectors/case02/result_xy.txt
heatmap_x 0
heatmap_y 0
target_x 4
target_y 4
target_score 0
```

`target_score = 0` 이므로 `SCORE_TH = 0` 에서 `0 > 0 == false` → **`target_valid = 0`**. 표적 없는 프레임이 의도대로 무효 처리된다.

v03 실측값과 기본 임계값 판정은 다음과 같다. A가 RTL·CPU 양쪽에서 동일 값을
재현했으며, 예시 수치만 정정하고 승인 판정은 변경하지 않는다.

| Case | `target_score` | `SCORE_TH=0`의 `target_valid` |
|---|---:|:---:|
| `case00` | `8` | `1` |
| `case01` | `126` | `1` |
| `case02` | `0` | `0` |

즉 현재 세 벡터가 `valid=1` / `valid=1` / `valid=0`을 모두 덮는다.

> 다만 이 값 하나만으로 `SCORE_TH=0`이 현장에서 충분하다고 단정할 수는 없다. §2 #2 참조.

### 1-5. NPU Input Buffer Interface (`ext_we` / `ext_addr[12:0]` / `ext_data[7:0]`) — 승인

**B 산출물에 영향 없음.** 이 인터페이스는 A/C 영역이고 B가 바꿀 것은 없다.

다만 B의 `input_event.hex` 덤프 순서가 C가 쓸 주소 순서와 **동일함을 확인했다.**

CHW 텐서를 `reshape(-1)` 로 펴면 index는

```
index = c * (64*64) + y * 64 + x
      = (c << 12) | (y << 6) | x
```

이고, 이는 A가 지정한 `(polarity << 12) | (y << 6) | x` 와 정확히 같은 식이다. `ext_addr[12:0]` 13bit = 2×64×64 = 8192 주소 공간과도 맞는다.

따라서 **C는 `input_event.hex`를 첫 줄부터 순서대로 `ext_addr = 0, 1, 2, ...` 에 그대로 써 넣으면 된다.** 재정렬 불필요.

`input_event.hex` 8192줄, 한 줄당 대문자 HEX 2자리, 헤더·주소 표기·빈 줄 없음 — `$readmemh` 직접 로드 가능한 형식임을 확인했다.

---

## 2. A가 B에게 물어본 미해결 항목 현황 (`B_TO_A_DELIVERY_SPEC.md` §10)

| # | 항목 | 상태 | 비고 |
|---|---|---|---|
| 1 | `nn.Conv2d(padding=?)` | **해결** | `1 / 1 / 1 / 0`. §1-2 표 참조 |
| 2 | 표적 없는 프레임 Heatmap max score 분포 | **TBD 유지** | 아래 참조 |
| 3 | `D3_FREEZE_REQUEST_A_001` 승인 | **해결** | 본 문서로 승인 |

### #2 상세 — 정직한 현황 보고

**아직 TBD다. 측정하지 못했다.**

- 사유: **no-target calibration trace(표적 없는 실제 프레임 모음)가 아직 저장소에 없다.** 데이터가 없어서 분포를 못 냈다. 추정값으로 채우지 않았다.
- 도구는 준비 완료: `ai/calibrate_score_th.py` 가 이미 구현돼 있다. `--input-dir` 로 no-target NPZ 폴더만 주면 즉시 산출된다 (`ai/calibrate_score_th.py:113-140`). 산출물은 `min / max / mean / std / p90 / p95 / p99` 와 `recommended_score_th = ceil(p99)` (`ai/calibrate_score_th.py:57-69`).
- 수집 경로도 준비 완료: `ai/dataset.py --mode collect-no-target` 이 `sample_purpose = "NO_TARGET_SCORE_TH"` 로 표시된 NPZ를 저장한다.
- **현재 알려진 유일한 데이터점**: zero-input 합성 프레임 max score = `0` (`test_vectors/case02/result_xy.txt`). 이건 실제 센서 노이즈가 아니라 완전 무입력이므로 분포의 하한일 뿐, 대표값이 아니다.

> **B 입장**: 실측 분포가 나올 때까지 **`SCORE_TH = 0` 기본값 유지에 동의한다.** 실제 trace 확보 후 `p99` 기준으로 재제안하겠다. 그때 값이 올라가면 A/C에 별도 회신하겠다. `SCORE_TH`는 런타임 레지스터 값이지 Golden에 구운 상수가 아니므로, 나중에 바뀌어도 Weight·Test Vector 재생성은 필요 없다.

---

## 3. `D3_FREEZE_APPROVAL_A_TO_B_001.md` §6 B 확인 항목

A가 남긴 `B 확인: [ ]` 항목을 B 구현과 대조했다. **전부 일치한다.**

| # | 확인 항목 | B 구현 | 근거 |
|---|---|---|---|
| 1 | Padding `1 / 1 / 1 / 0` | 일치 | `weights/scales.json:21,40,59,78` / `ai/train.py:74-105` |
| 2 | Cross-Correlation (수학적 Convolution 아님) | 일치 | `F.conv2d` 사용 (`ai/export_b_delivery.py:304`). PyTorch `conv2d`는 정의상 cross-correlation |
| 3 | Kernel flip 없음 | 일치 | 덤프 전 flip 연산 없음. `weight.reshape(-1)` 로 그대로 씀 (`ai/export_b_delivery.py:615`) |
| 4 | Weight Layout `OIHW` `[O][I][KY][KX]`, KX fastest | 일치 | PyTorch `Conv2d.weight` 가 `(out, in, kh, kw)`. C-order `reshape(-1)` 이므로 KX가 가장 빠르게 변함 |
| 5 | Bias 없음 | 일치 | `nn.Conv2d(..., bias=False)` 4개 전부 (`ai/train.py:80,88,96,104`), `F.conv2d(..., bias=None)` (`ai/export_b_delivery.py:307`) |

Weight 파일 줄 수도 위 layout 기준과 맞는다.

| 파일 | `O×I×KY×KX` | 기대 | 실측 |
|---|---|---:|---:|
| `conv1_weight_int8.mem` | `8×2×3×3` | 144 | 144 |
| `conv2_weight_int8.mem` | `16×8×3×3` | 1152 | 1152 |
| `conv3_weight_int8.mem` | `32×16×3×3` | 4608 | 4608 |
| `conv4_weight_int8.mem` | `1×32×1×1` | 32 | 32 |

**B 확인 완료. `D3_FREEZE_APPROVAL_A_TO_B_001` §6 전 항목 이견 없음.**

---

## 4. 함께 고정된 값 (참고)

변경 요청 아님. A/C가 RTL 상수로 쓸 값들이다.

| 항목 | 값 |
|---|---|
| Rounding | `ties-away-from-zero` |
| Requant SHIFT | `24` 고정 |
| Clamp | Conv1~3 `[0, 127]` / Conv4 `[-128, 127]` |
| Requant Multiplier | `conv1 467380` / `conv2 63027` / `conv3 15491` / `conv4 10812` |
| Heatmap | `8×8`, cell size `8`, `target = cell*8 + 4` |

`requant_M.mem` 4줄이 `scales.json` 각 레이어 `multiplier`와 일치함을 재확인했다.

```
conv1: scales.json=467380  requant_M.mem=000721B4 (=467380)  OK
conv2: scales.json=63027   requant_M.mem=0000F633 (=63027)   OK
conv3: scales.json=15491   requant_M.mem=00003C83 (=15491)   OK
conv4: scales.json=10812   requant_M.mem=00002A3C (=10812)   OK
```

---

## 5. Version / Provenance 참고

| 항목 | 값 |
|---|---|
| Base Spec (전달물 메타데이터) | `common_v1.5` |
| Source Checkpoint Spec | `common_v1.2` |
| Model / Weight / Golden / TestVec | `model_v01` / `weight_v01` / `golden_v01` / `testvec_v01` |

`scales.json` / manifest / handoff의 `base_spec_version` 은 `common_v1.5` 로 정렬했다. 반면 **체크포인트 내부에 기록된 `base_spec_version = common_v1.2` 는 일부러 그대로 뒀다.** 그 모델이 실제로 v1.2 시절에 학습된 것이 사실이고, provenance는 정직하게 남기는 편이 맞다고 판단했다. Handoff / manifest에 `Source Checkpoint Spec: common_v1.2` 가 보이는 것은 오류가 아니라 의도다.

v1.3 / v1.4 / v1.5의 변경사항(Conv 경계 규칙 Freeze, CHW, AXI Register, Pan/Tilt 2 헤드)은 **B 산출물의 수치를 하나도 바꾸지 않는다.** 실제로 재생성 후 Weight 4개 파일과 `requant_M.mem`의 sha256이 이전과 바이트 동일했고, `scales.json`은 `base_spec_version` 문자열 한 줄만 달라졌다. §13 Version Lock에 따라 `*_v01` 버전 문자열은 그대로 유지했다.

---

## 6. 승인란

```
B 승인: [x] 2026-08-22
대상   : D3_FREEZE_REQUEST_A_001 (5개 항목 전부)
판정   : 승인. 수정 요청 없음.
조건   : 없음. (SCORE_TH 실측 분포는 §2 #2대로 후속 회신)
```

---

## 7. A에게 요청

**`docs/freeze/D3_FREEZE_REQUEST_A_001.md` 정본의 B 체크박스를 A가 직접 갱신해 주기 바란다.** 본 문서를 그 근거로 인용해도 좋다.

B가 정본을 직접 고치지 않는 이유는 공통 지침 **§5.4(공유 파일 단독 수정 금지)** 에 따라 `docs/` 이하 공유 규격 문서는 소유자만 수정하기 때문이다. 같은 이유로 `D3_FREEZE_APPROVAL_A_TO_B_001.md` §6의 `B 확인: [ ]` 체크박스도 B가 직접 건드리지 않았다. **§3의 대조 결과를 근거로 A가 체크해 주면 된다.**
