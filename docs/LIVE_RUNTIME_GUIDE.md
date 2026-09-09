# Live Runtime 운용 가이드 — 실시간 파란 표적 추적

| 항목 | 내용 |
|---|---|
| 소유 | A |
| 작성일 | 2026-08-30 |
| 대상 모델 | `model_v04_demo_masked_radius1_x1` / `DEMO_BLUE_01` / **`DEMO_ONLY`** |
| 전신 문서 | `docs/RUNTIME_COLOR_MASK_BLOCKER.md` (블로커 분석. 규격·원리는 거기가 정본) |
| 관련 | `docs/runbooks/ONE_DAY_BLUE_TARGET_DEMO_RUNBOOK.md` §4~§7 (설계) |

> **보드 자체시험(STEP 1~7)과 다른 프로그램이다.**
> 자체시험 = `npu_test.elf` + `docs/PHASE4_BOARD_TEST_GUIDE.md` §12.0
> Live 시연 = `live_tracker.elf` + 이 문서
> **먼저 자체시험을 통과시켜라.** 그게 안 되면 Live 는 볼 필요가 없다.

---

## 1. 전체 경로

```text
[PC]  Camera  previous / current Color Frame (640x480 BGR)
        |
        |  HSV Blue Gate (hue 88~118, sat>=120, val>=100)
        |  morphology OPEN/CLOSE 3x3 x1
        |  findContours -> 면적 250~12000 -> 최대 blob -> FILLED
        |  cv2.resize 64x64 INTER_AREA -> >0
        |  cv2.dilate MORPH_ELLIPSE 3x3 (radius 1) x1              [B 원본]
        v
      64x64 bool Mask
        |
        |  previous/current grayscale 차분 -> +-임계 -> 64x64 칸 카운트  [A 재구성]
        v
      64x64x2 Event Tensor  (CH0 Positive / CH1 Negative)
        |
        |  masked[~mask] = 0                                       [B 원본]
        v
      CHW signed INT8 8192 byte    addr = (polarity<<12)|(y<<6)|x
        |
        |  NPUL Frame (sparse index/value + CRC32)  <- 43 개면 145 byte
        v
    ===== UART 115200 8N1  /dev/ttyUSB1 =====
        |
[Zybo PS]  live_tracker.elf
        |  CRC 검사 -> 8192 byte 복원
        |  npu_load_tensor() -> npu_start() -> npu_wait_done()
        v
[Zybo PL]  NPU INT8 추론  125,845 cycle @100MHz = 1.258 ms
        |
        |  npu_target_valid / x / y / score
        v
[Zybo PL]  C 제어부 (rtl/control/)  ** PS 를 안 거친다 **
           dual_head_control -> Servo PWM
           laser_interlock   -> LASER_EN
```

**PS 는 Servo/Laser 를 한 번도 안 건드린다.** NPU 결과가 RTL 안에서 바로 C 제어부로
간다 (`rtl/integration/top_system_c.v:329-331`). PS 는 Tensor 를 넣어 주는 일만 한다.

**`INPUT_SRC=0` + PS-managed START 경로다.** AXI Register Map 을 한 비트도 안 바꾼다.
§22 CHANGE REQUEST 대상이 아니고 **CR A-004 / `WINDOW_SRC=1` 과 무관하다.**

---

## 2. 파일

| 파일 | 역할 | 출처 |
|---|---|---|
| `tools/live_demo/camera_sender.py` | PC 송신기. 카메라·replay·손상시험 전부 | A |
| `tools/live_demo/protocol.py` | Frame 인코딩 / CRC32 | A |
| `tools/live_demo/color_mask.py` | Mask 생성·적용 | **`build_mask`/`apply_mask` 는 B 원본** |
| `tools/live_demo/event_tensor.py` | Frame 차분 → Tensor, CHW 변환 | **A 재구성** (§6 경고) |
| `tools/live_demo/color_masked_event_v02_radius1.json` | 동결 Config | **B 원본** `f6533bc7…7036` |
| `tools/live_demo/_b_original_color_masked_event.py.ref` | B 원본 대조용 사본 | **B 원본** `c02d6993…f0c2` |
| `sw/live_tracker.c` | 보드측 수신·추론 루프 | A |
| `sw/live_protocol.h` | Frame 규격 + CRC32 (C) | A |
| `sw/sim/test_live_protocol.c` | C↔Python 교차 시험 | A |
| `tools/live_demo/test_protocol.py` | 같은 시험 Python 측 | A |
| `tools/live_demo/test_live_host.sh` | 호스트 종단 시험 | A |
| `results/live_tracker.elf` | 보드 ELF `cb23a4d4306c669d428663d4a8356ed7` | A |

---

## 3. 준비

### 3.1 PC 쪽

```bash
python3 -c "import serial; print(serial.__version__)"     # 3.5 확인됨
python3 -c "import cv2"                                    # ** 없으면 아래 **
```

**이 PC 에는 `cv2` 가 없다.** 시스템 python 은 PEP 668 로 막혀 있으니 venv 를 써라.

```bash
python3 -m venv ~/npu_live_venv
~/npu_live_venv/bin/pip install opencv-python numpy pyserial
~/npu_live_venv/bin/python tools/live_demo/camera_sender.py --camera 0
```

시험 1~3 (replay / zero / corrupt) 은 **`cv2` 없이 시스템 python 으로 그냥 된다.**

### 3.2 보드 쪽

```bash
md5sum results/npu_soc_cfull.bit results/live_tracker.elf
# b6119c0402d77d615e59cc3333b03c7a  results/npu_soc_cfull.bit
# cb23a4d4306c669d428663d4a8356ed7  results/live_tracker.elf
```

`.bit` 은 **자체시험과 같은 것**을 쓴다. `.elf` 만 `live_tracker.elf` 로 바꾼다.

```tcl
set P /home/nslee/workspace_ondevice_3/NPU_Project
connect
targets -set -filter {name =~ "APU*"}
rst -system
after 2000
fpga -file $P/results/npu_soc_cfull.bit
targets -set -filter {name =~ "*Cortex-A9*#0*"}
source $P/build/vitis_ws/npu_test/_ide/psinit/ps7_init.tcl
ps7_init
ps7_post_config
dow $P/results/live_tracker.elf
con
```

배너가 나오면 준비 끝:

```text
 NPU Live Tracker  (a_live_v01)
   protocol : NPUL v1   tensor 8192 byte CHW
   path     : INPUT_SRC=0 (PS load) + PS-managed START
READY
```

`FATAL npu_init` 이 나오면 옛 비트스트림이다 (`VERSION` != `0x4E500101`).

> **UART 를 두 곳에서 열지 마라.** `tools/uart_log.py` / VS Code Serial Monitor /
> `camera_sender.py` 가 전부 `/dev/ttyUSB1` 을 쓴다. **Live 시연 중에는
> `camera_sender.py` 하나만 연다** — 송신기가 응답 줄을 직접 읽어 찍는다.
> `fuser -v /dev/ttyUSB1` 로 확인해라.

---

## 4. 시험 순서 — 이 순서로만 올라가라

### 시험 1 · Golden 재현  (보드 필요, 카메라 불필요)

```bash
python3 tools/live_demo/camera_sender.py \
    --replay-hex test_vectors/case00/input_event.hex --port /dev/ttyUSB1
```

```text
기대:  RES seq=0 valid=1 x=36 y=28 score=43 cycle=125845 nz=43
```

**`score=43` 이 아니면 여기서 멈춰라.** `8` 이면 `model_v03` weight 가 구워진
비트스트림이고, `127` 이면 v01 dummy 다. `.bit` 부터 다시 내려라.

case01 은 `x=4 y=4 score=101`, case02 는 `valid=0` 이 나와야 한다.

### 시험 2 · 무표적 = 전 0 Tensor

```bash
python3 tools/live_demo/camera_sender.py --zero --port /dev/ttyUSB1
```

```text
기대:  RES seq=0 valid=0 x=4 y=4 score=0 nz=0
```

`valid=0` 이면 C 의 `laser_interlock` 이 자격을 안 준다. **레이저가 켜지면 안 된다.**

### 시험 3 · 손상 Packet 거부

```bash
for m in crc payload magic version len; do
  python3 tools/live_demo/camera_sender.py \
      --replay-hex test_vectors/case00/input_event.hex --corrupt $m --port /dev/ttyUSB1
done
```

| `--corrupt` | 기대 응답 |
|---|---|
| `crc` | `ERR crc seq=…` |
| `payload` | `ERR crc seq=…` (payload 를 건드려도 CRC 로 잡힌다) |
| `len` | `ERR len=65535` |
| `magic` | **응답 없음** — 조용히 재동기화하는 게 정상이다 |
| `version` | `ERR frame code=-2` |

손상 뒤에 시험 1 을 다시 돌려 정상 복귀하는지 봐라.

### 시험 4 · 실제 카메라, **레이저 미연결**

```text
SW1 (P15) laser_arm_hw     ** DOWN (0) **
SW3       emergency_stop   DOWN
레이저 KY-008              ** 연결하지 않는다 **
```

```bash
~/npu_live_venv/bin/python tools/live_demo/camera_sender.py \
    --camera 0 --port /dev/ttyUSB1 --frames 0 --interval 0.05
```

한 줄씩 이렇게 나온다:

```text
  -> seq=12     139 byte  mask=  52px  nonzero=  37  max= 80
     RES seq=12 valid=1 x=36 y=28 score=41 cycle=125845 nz=37
```

**볼 것.**

| 증상 | 뜻 | 대응 |
|---|---|---|
| `mask=   0px  [표적 없음]` | HSV Gate 가 파란 표적을 못 찾았다 | 조명·마커 색. §6 |
| `mask` 은 잡히는데 `nonzero=0` | 표적이 안 움직였다 (차분이 0) | 표적을 흔들어라 |
| `nonzero` 이 수백~수천 | `--diff-threshold` 가 너무 낮다 | 20~30 으로 올려라 |
| `valid=0` 이 계속 | score 가 `SCORE_TH=0` 이하 | Mask 안에 Event 가 너무 적다 |
| `x`/`y` 가 튄다 | `d=1`(8 px) 오차. B 가 경고한 구간 | C 의 3 연속 확인이 걸러낸다 |

`--calibrate` 대신 `--dry-run` 으로 보드 없이 통계만 볼 수도 있다.

### 시험 5 · 팬틸트 추적  (서보 연결, 레이저 여전히 미연결)

C 의 `dual_head_control` 이 알아서 따라간다. **PS 는 아무것도 안 한다.**
`0x58 SERVO_POS_STAT` 이 128 에서 움직이면 동작 중이다.

```bash
python3 tools/live_demo/camera_sender.py --ping --port /dev/ttyUSB1
# PONG seq=0 ok=… crc_err=… bad=… npu_err=… ctrl=0x……
```

> **서보 축 방향과 실물 안전 범위는 C 회신 대기다** (`A_TO_C_V02_REQUEST_001.md`).
> 부호가 반대면 표적 반대로 돈다. **처음엔 손으로 막을 수 있는 범위에서 돌려라.**

### 시험 6 · 무표적에서 정지

표적을 화면 밖으로 뺀다. `mask=0px` → Tensor 전 0 → `valid=0` →
C 의 `TARGET_TIMEOUT_FRAMES=3` 이 추적을 끊어야 한다.

### 시험 7 · 레이저 — **마지막에만**

아래를 **전부** 확인한 뒤에만 연결한다.

```text
[ ] 시험 1~6 전부 통과
[ ] 시험 2 / 6 에서 valid=0 일 때 LASER_EN=0 을 눈으로 확인
[ ] SW3 emergency_stop 을 올리면 즉시 꺼지는지 확인
[ ] KY-008 전류 / mW / Class 증빙 수령       <- A_TO_C_V02_REQUEST_001 [C 대기]
[ ] 보안경, 반사물 제거, 사람 없는 방향
```

C 의 `laser_interlock` 이 이미 갖고 있는 방어선 — **값을 낮추지 마라**:
`LOCK_CONFIRM_UPDATES=3` / `target_locked` (|target-32| ≤ 4) /
`TARGET_TIMEOUT_FRAMES=3` / `MAX_ON_FRAMES=25`.

### 시험 8 · 최종 시연 영상 1 개

---

## 5. 호스트 회귀 (보드·카메라 없이)

```bash
cd sw && make live
```

| 시험 | check | 무엇을 |
|---|---:|---|
| `test_live_protocol` (C) | **34** | CRC32 표준값, 상수, Frame 파싱, 손상 5 종, sparse 방어 |
| `test_protocol.py` (Python) | **41** | 같은 것 + case00/01/02 왕복 무손실 |
| `test_live_host.sh` | **15** | Python 이 만든 스트림을 `live_tracker.c` 가 실제로 처리 |

**합 90 check.** C 와 Python 이 **같은 Frame 바이트열**을 시험파일에 박아 놓았다 —
한쪽만 고치면 깨진다. 그게 두 언어가 어긋나는 걸 잡는 장치다.

```text
crc32("123456789") = 0xcbf43926      <- IEEE 802.3 표준 검사값. 양쪽 다 통과
PING  seq=7        = 4e50554c0103070000006f30e9a0
SPARSE seq=0x1234  = 4e50554c010134120b000300000001ff0f7fff1fc82cb9cf4a
```

> **`make live` 는 추론 결과를 검사하지 않는다.** `sw/sim/npu_mock.c` 는
> `npu_axi.v` 의 **레지스터 동작** 복제본이지 CNN 이 아니다. 그래서 호스트
> 실행에서 `valid/x/y/score` 는 전부 0 으로 나오고 **그게 정상이다.**
> 추론이 맞는지는 RTL 48/48 과 `make cpu` 21 check 가 이미 증명했고,
> 실제 `(36,28,43)` 은 **시험 1** 에서 확인한다.

---

## 6. 한계 — 반드시 같이 말할 것

### 6.1 Event Tensor 생성기는 A 재구성이다

B 최종 ZIP 에는 Mask **적용기**(`color_masked_event.py`)만 들어 있고, Tensor 를
처음 만드는 `build_v06_dataset.py` 는 **없다** (납품서 §4 패키지 목록 확인).

`tools/live_demo/event_tensor.py` 는 A 가 공통규격 §7.1·§7.4 와 `case00` 실측으로
역산한 것이다. 근거는 그 파일 머리말에 적었다 (640x480 → 칸당 10x7.5 픽셀 →
칸 최댓값 75~80, `case00` 실측 최댓값 56 이 그 안에 든다).

**`--diff-threshold` 는 역산이 불가능했다.** 기본 12 는 A 가 고른 값이다.

> **Golden 재현이 목적이면 `--replay-hex` 를 써라.** 그 경로는 이 재구성 코드를
> 아예 타지 않고 B 가 준 `input_event.hex` 를 그대로 보낸다.

### 6.2 HSV Gate 도 일부 A 재구성이다

B `build_mask()` 는 `color_presence_gate.detect_target_presence_detailed()` 를
부르는데 **그 모듈은 최종 ZIP 에 없다.** A 가 동결 Config 의 9 개 값으로
`hsv_gate_mask()` 를 다시 만들었다 (`color_mask.py`).

재구성 오차는 "HSV `inRange` + morphology OPEN/CLOSE 결과가 같은가" 하나로 좁혀진다 —
그 뒤 findContours / 면적 필터 / 최대 blob / resize / dilate / mask 적용은
**B 원본 코드 그대로**다.

### 6.3 무표적 FPR `0.0000` 은 CNN 성능이 아니다

Color Gate 가 표적을 못 찾으면 Mask 가 전부 False 가 되고 Tensor 가 통째로 0 이
된다. 전 0 입력이면 score 도 0 이다. **전처리가 만든 값이다.**

A 가 합성 프레임으로 직접 확인한 것 (2026-08-30):

```text
[무표적] Gate 미검출 mask 화소 = 0
  masking 전 nonzero 4096 -> masking 후 0
```

### 6.4 조명이 바뀌면 안 돈다

HSV Gate 는 **촬영 시점에 고정된 값**이다 (`frozen_at_utc: 2026-08-29`).
`hue 88~118 / sat≥120 / val≥100` 밖으로 나가면 Blob 을 못 찾는다.
시연 조명에서 먼저 시험 4 로 `mask=…px` 가 잡히는지 확인해라.

### 6.5 이 모델은 `DEMO_ONLY` 다

허용 표현 / 금지 표현은 `A_TO_B_V06_E4_DEMO_FINAL_APPROVAL_001.md` §3 과
`docs/PHASE4_BOARD_TEST_GUIDE.md` §9 가 정본이다. 요약:

> **허용** — "PS Color Gate 가 통제된 하루 표적의 영역을 선택하고,
> FPGA INT8 NPU 가 마스킹된 Event Tensor 에서 위치를 추론한다."
>
> **금지** — "FPGA NPU 단독으로 임의의 물체를 인식한다" /
> "일반 환경에서 검증됐다" / "`model_v04 FINAL` 이 확정됐다"

### 6.6 C 의 하드웨어 Event 경로로는 못 돌린다

`src_x/src_y/src_pol` 에는 **색 정보가 없어서** HSV Gate 를 원리적으로 만들 수 없다.
`INPUT_SRC=1` 은 Mask 안 걸린 날것 Tensor 를 넣는다 — 학습 분포가 아니다.
자세한 건 `docs/RUNTIME_COLOR_MASK_BLOCKER.md` §2.

---

## 7. 성능

| 항목 | 값 | 근거 |
|---|---:|---|
| NPU 추론 | **1.258 ms** (125,845 cycle @100MHz) | 데이터 무관. RTL 48/48 |
| case00 Frame 크기 | **145 byte** (sparse) | nonzero 43 개 |
| 같은 것 raw 로 | 8206 byte | 56 배 |
| UART 전송 @115200 | **12.6 ms** / raw 712 ms | `make live` [7] 출력 |
| case01 (nonzero 602) | 1822 byte / 158 ms | 동 |
| case02 (전 0) | 16 byte / 1.4 ms | 동 |

**전송이 추론보다 10 배 느리다.** Mask 가 성길수록 빨라지는 구조라
실제 시연에서는 case00 수준(수십 ms)이 나온다.

> 더 빠르게 하려면 baud 를 올리면 된다 (`--baud 921600`). 보드측 BSP 설정도
> 같이 바꿔야 하고 **아직 실측 안 했다.** 기본값 115200 으로 먼저 통과시켜라.

---

## 8. 아직 안 한 것

| 항목 | 막고 있는 것 |
|---|---|
| **시험 1~8 전부** | 사람이 보드 앞에 앉아야 한다. **한 줄도 실측 안 했다** |
| 카메라 실물 연결 | Webcam + 파란 마커 + 조명 |
| `--diff-threshold` 실측 튜닝 | 시험 4 를 해봐야 정한다 |
| Servo 축 방향 / 안전 범위 | `A_TO_C_V02_REQUEST_001.md` **[C 대기]** |
| KY-008 전류/mW/Class | 동 **[C 대기]**. 이거 없이 레이저 켜지 마라 |
| `event_tensor.py` bit-exact 확인 | B `build_v06_dataset.py` 미납품 |
| Qt 모니터링 앱 | CLI 부터. `docs/MONITORING_APP_IMPLEMENTATION_GUIDE.md` |

> **§35 — 이 문서에 보드 실측값은 한 줄도 없다.** 위 표의 145 byte / 12.6 ms 는
> 호스트에서 계산한 Frame 크기와 baud 산술이고, 1.258 ms 는 RTL cycle 수다.
