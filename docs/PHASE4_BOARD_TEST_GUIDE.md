# Phase 4 — 보드에서 뭘 어떻게 확인하는가

> **담당:** A · **대상 보드:** Digilent Zybo Z7-20 (`xc7z020clg400-1`)
> **쓰는 파일:** A 단독 `results/npu_soc.bit` / **A+C 전 기능 `results/npu_soc_cfull.bit`**
> · `results/npu_test.elf` (**셋 다 2026-08-30 재생성본. `.bit` 과 `.elf` 를 짝으로 써라**)
> **소요:** 처음 하면 20~30분, 익숙해지면 5분
>
> **지금 바로 재시험하려면 → §12.0 블록 하나만 보면 된다.**
>
> 이 문서만 보고 순서대로 따라가면 된다. **한 동작마다 "어디를 봐야 하는가"** 를 표로 적었다.
> 아래 기대값은 전부 이 저장소에서 실측·재현된 값이다 (`docs/PHASE4_VERIFICATION_LOG.md`).

---

## 0. 한 장 요약 — 전체 흐름

| # | 내가 하는 동작 | 어디를 본다 | 정상이면 | 아니면 → 이동 |
|:-:|---|---|---|---|
| 1 | 점퍼 확인 후 전원 ON | 보드 위 **LD13 (PGOOD)** 빨강 | 계속 켜짐 | §8 A-1 |
| 2 | USB 케이블 연결 | PC `lsusb` / `/dev/ttyUSB*` | FTDI `0403:6010` 인식. `ttyUSB*` 1~2개 | §8 A-2 |
| 3 | Hardware Manager 로 `.bit` 프로그램 | Vivado 로그 + 보드 **LD12 (DONE)** | `End of startup status: HIGH`, LD12 점등 | §8 B-1 |
| 4 | 보드 LED 관찰 | **LD0** | **아직 꺼져 있는 게 정상** (아래 §3.1) | — |
| 5 | 시리얼 터미널 열기 (115200) | 터미널 화면 | 아직 아무것도 안 나옴(정상) | §8 C-1 |
| 6 | `npu_test.elf` 다운로드·실행 | 터미널 + **LD0** | 배너 + STEP 1 출력. **이때부터 LD0 이 약 1.5 Hz 로 깜빡인다** | §8 C-2 / B-2 |
| 7 | STEP 1 확인 | `VERSION = 0x4e500101` | `[OK] VERSION 일치` | §8 D-1 |
| 8 | STEP 2 확인 | `[OK]` 13줄 | 전부 OK | §8 D-2 |
| 9 | STEP 3 확인 | `INBUF_ADDR = 8192` | `[OK]` 2줄 | §8 D-3 |
| 10 | STEP 4 확인 | `x/y/score/cycle` 4개 | **`36 / 28 / 43 / 125845`** | §8 D-4 |
| 11 | STEP 4 직후 LED | **LD2** | **켜진 채로 유지** | §8 D-4 |
| 12 | STEP 5 확인 | `cycle 범위` | `125845 ~ 125845`, 실패 0회 | §8 D-5 |
| 13 | STEP 6 확인 | `tick/sec`, `INT8 … tick` | tick > 0. `[OK]` 2줄 | §6.6 |
| — | ↑ **08-28 1차 시험에서 여기가 FAIL 났다** (tick 0). ELF 수정 완료 | — | `833eb0fb…` ELF 인지 확인 | §6.6 · 검증로그 §16 |
| 14 | STEP 7 확인 | `C 논리가 … 비트스트림이다` | 구운 `.bit` 과 일치 | §6.7 |
| 15 | 최종 줄 확인 | 마지막 박스 | **`결과: PASS (실패 0건)`** | — |
| 16 | UART 로그 저장 | `results/board_uart_log.txt` | 완주 세션 저장 | — |

> **`VERSION = 0x4e500100` 이 보이면 옛 비트스트림이다** (CR A-003 이전).
> `.bit` 을 다시 구워라. **`[OK]` 가 9 줄이면 옛 ELF 다** (`a_soc_v01`).
>
> **주의 — 2026-08-30 부터 VERSION 만으로는 옛 파일을 못 거른다.** weight 가 v03 → v04 로
> 바뀌었는데 `VERSION` 은 `0x4E50_0101` 그대로다. 옛 `.bit`/`.elf` 는 STEP 1~3 을 그냥
> 통과하고 **STEP 4 에서 `score` 로 잡힌다** (`43` 이 아니라 `8` 이 나온다).
> **굽기 전에 md5 를 대조해라** — §12.0.

---

## 1. 준비물

| 항목 | 내용 | 비고 |
|---|---|---|
| 보드 | Zybo Z7-20 | Z7-10 아님. part `xc7z020clg400-1` |
| 케이블 | micro-USB 1개 | **PROG/UART (J12)** 포트에 꽂는다 |
| 전원 | USB 급전 또는 5V 어댑터 | JP6 로 선택 |
| PC | Vivado / Vitis **2024.2** | `source /home/nslee/xilinx/Vivado/2024.2/settings64.sh` |
| 파일 | `results/npu_soc.bit`, `npu_soc.xsa`, `npu_test.elf` | 이미 이 저장소에 있음 |

> **B/C 산출물은 필요 없다.** 이번 시험은 A 단독 경로(PS → AXI → NPU → 결과)만 본다.

---

## 2. 보드 점퍼·커넥터 세팅

> 실크 인쇄가 정본이다. designator 가 다르면 **글자(JTAG / USB / PROG-UART)** 를 기준으로 맞춘다.

| 점퍼/스위치 | 위치 | 의미 |
|---|---|---|
| **JP5** (부팅 모드) | **JTAG** | JTAG 로 bitstream/ELF 를 직접 내려보낸다. SD/QSPI 로 두면 안 됨 |
| **JP6** (전원 소스) | **USB** (또는 WALL + 어댑터) | USB 급전이면 어댑터 불필요 |
| **SW4** (전원 스위치) | **ON** | |
| **J12** micro-USB | PC 연결 | JTAG + UART 겸용 (FTDI 2채널) |

**LED 위치 (보드 실물):**

| LED | 이름 | 이 프로젝트에서의 의미 | 핀 |
|---|---|---|---|
| **LD13** | PGOOD (**빨강**) | 보드 전원 정상 — 전원 넣으면 계속 켜짐 | 보드 고정 |
| **LD12** | DONE (**노랑**) | PL configuration 완료. `.bit` 굽기 전엔 소등 | 보드 고정 |
| **LD0** | 사용자 LED 0 | **heartbeat** — `hb_cnt[25]`, 약 1.49 Hz | M14 |
| **LD1** | 사용자 LED 1 | `npu_busy` (추론 중) | M15 |
| **LD2** | 사용자 LED 2 | `npu_target_valid` (표적 검출됨) | G14 |
| **LD3** | 사용자 LED 3 | `irq` (= `IRQ_EN & DONE`) | D18 |

근거: `constraints/zybo_z7_20_top.xdc`, `rtl/integration/top_system.v:142`

---

## 3. 단계 1 — Bitstream 프로그램

```bash
source /home/nslee/xilinx/Vivado/2024.2/settings64.sh
vivado &          # GUI -> Open Hardware Manager -> Open target -> Auto Connect
```

Hardware Manager 에서:

1. `xc7z020_1` 디바이스 우클릭 → **Program Device**
2. Bitstream file = `results/npu_soc.bit`
3. Debug probes file = **비움**
4. **Program**

### 이때 보는 것

| 보는 곳 | 정상 | 뜻 |
|---|---|---|
| Vivado Tcl Console | `INFO: [Labtools 27-3164] End of startup status: HIGH` | configuration 성공 |
| 보드 **LD12 (DONE)** | 점등 | FPGA 가 설계를 실제로 물고 있음 |
| 보드 **LD0** | **아직 소등** | 정상이다. 이유는 §3.1 |
| 보드 LD1/LD2/LD3 | 전부 소등 | 아직 추론 안 했으니 정상 |

### 3.1 여기서 LD0 은 아직 안 깜빡인다 (정상)

Hardware Manager 로 `.bit` 만 구우면 **PL 은 configuration 됐지만 아직 리셋 상태**다.
헷갈리기 쉬운 지점이라 이유를 적어 둔다.

| 무엇 | `.bit` 프로그램 직후 | `ps7_init` 실행 후 |
|---|---|---|
| PL configuration (LD12) | 완료, 점등 | 그대로 |
| `FCLK_RESET0_N` | **asserted (Low)** — SLCR `FPGA_RST_CTRL(0xF8000240)` POR 기본값이 리셋 걸린 상태 | **해제 (High)** |
| `rst_ps7_100M/peripheral_aresetn` | Low | High |
| `top_system` 의 `hb_cnt` | `!s_axi_aresetn` 으로 0 고정 | 카운트 시작 |
| **LD0** | **소등 (정상)** | **약 1.5 Hz 깜빡임** |
| `FCLK_CLK0` | PLL bypass 상태의 기본 분주 | 100 MHz |

리셋 경로: `ps7/FCLK_RESET0_N` → `rst_ps7_100M/ext_reset_in` → `peripheral_aresetn`
→ `npu_0/s_axi_aresetn` → `hb_cnt` (`rtl/integration/top_system.v:138`)
근거: `NPU_Pr_vivado.gen/sources_1/bd/npu_bd/hw_handoff/npu_bd.hwh` 의 `SIGNAME="ps7_FCLK_RESET0_N"`,
`build/vitis_ws/npu_test/_ide/psinit/ps7_init.tcl:223` `mask_write 0XF8000240 0xFFFFFFFF 0x00000000`
(FCLK reset 해제) 와 `:37` `mask_write 0XF8000170 0x03F03F30 0x00200500` (FCLK0 = 100 MHz).

> 즉 **LD0 은 §5 에서 ELF 를 내리거나 `ps7_init` 을 돌린 뒤에 깜빡이기 시작한다.**
> `.bit` 만 굽고 LD0 이 죽어 있다고 §8 로 가지 마라. §5 까지 갔는데도 안 깜빡이면 그때가 → §8 B-2

**깜빡임 주기 계산 근거:** `100 MHz / 2^26 = 1.49 Hz` (토글 0.336 s, 전체 주기 0.671 s).
"1초에 한 번보다 살짝 빠르다" 정도면 맞다.

---

## 4. 단계 2 — UART 열기

Zybo 의 FTDI 는 2채널이라 `/dev/ttyUSB0`(JTAG) / `/dev/ttyUSB1`(UART) 로 잡힌다.
**UART 는 보통 번호가 큰 쪽**이다.

```bash
ls /dev/ttyUSB*
sudo usermod -aG dialout $USER      # 권한 없으면 (재로그인 필요)

# 아무거나 하나 — 로그를 파일로 남기는 걸 권장
picocom -b 115200 /dev/ttyUSB1
#   또는
screen /dev/ttyUSB1 115200
#   또는 로그 저장까지 한 번에 (증거 확보용, 이게 제일 좋다)
picocom -b 115200 --logfile results/board_uart_log.txt /dev/ttyUSB1
```

| 설정 | 값 |
|---|---|
| Baud | **115200** |
| Data | 8 |
| Parity | **N** |
| Stop | 1 |
| Flow control | **없음** |

### 이때 보는 것

| 보는 곳 | 정상 |
|---|---|
| 터미널 | **아무것도 안 나온다** — ELF 를 아직 안 돌렸으니 정상 |
| 포트 열림 여부 | `Terminal ready` 같은 메시지 후 프롬프트 없이 대기 |

---

## 5. 단계 3 — `npu_test.elf` 실행

> 이 머신에는 **통합(Unified) Vitis** 만 깔려 있다 (classic IDE 없음).
> 그래서 워크스페이스가 classic 프로젝트가 아니라 **component** 구조다.

### 방법 A — Vitis GUI (처음이면 이쪽)

```bash
source /home/nslee/xilinx/Vitis/2024.2/settings64.sh
vitis -w /home/nslee/workspace_ondevice_3/NPU_Project/build/vitis_ws &
```

왼쪽 **Vitis Components** 에서 `npu_test` 선택 →
**Flow** 패널의 **Run** (또는 상단 ▶) → 대상은 `ps7_cortexa9_0`.
Run 설정에서 **Reset entire system** 켜고, **Program FPGA** 는 §3 에서 이미 했으면 꺼도 된다.

### 방법 B — 커맨드라인 (`xsdb`) — 재현이 쉬워서 이쪽을 권장

```bash
source /home/nslee/xilinx/Vitis/2024.2/settings64.sh
xsdb
```

```tcl
set P /home/nslee/workspace_ondevice_3/NPU_Project

connect
targets -set -filter {name =~ "APU*"}
rst -system
after 2000

# 1) FPGA 를 여기서 굽는 경우 (§3 에서 이미 했으면 이 줄은 건너뛴다)
fpga -file $P/results/npu_soc.bit

# 2) PS 초기화 — 반드시 ELF 다운로드 '전'
targets -set -filter {name =~ "*Cortex-A9*#0*"}
source $P/build/vitis_ws/npu_test/_ide/psinit/ps7_init.tcl
ps7_init
ps7_post_config

# 3) 실행
dow $P/results/npu_test.elf
con
```

> **`ps7_init` 을 건너뛰지 마라.** DDR·클럭·MIO 가 초기화 안 된 상태로 ELF 가 돌면
> 아무 출력 없이 죽거나 UART 글자가 깨진다. (`ps7_init.tcl` 경로는 위 그대로.)

### 이때 보는 것

| 보는 곳 | 정상 |
|---|---|
| 터미널 | 아래 배너가 즉시 뜬다 |
| 보드 **LD0** | **여기서부터 깜빡이기 시작한다** (약 1.5 Hz). `rst -system` 직후 잠깐 멈췄다 `ps7_init` 후 재개 |

```text
=============================================
 NPU 보드 자체시험  (a_soc_v02)
 Zybo Z7-20 / xc7z020clg400-1 / 100 MHz
 AXI Base 0x40000000
 VERSION 기대 0x4e500101  (0x58/0x5C RO + Direct START 반영본)
 golden  x=36 y=28 score=43 (test_vectors/case00)
=============================================
```

> **`a_soc_v01` 배너가 뜨면 옛 ELF 다.** 새 ELF
> (`results/npu_test.elf` md5 `833eb0fbadd7e92b8536d161cd604a18`) 를 다시 올려라.
> 배너는 `a_soc_v02` 로 같아도 md5 가 `1776134b…` 면 **STEP 6 타이머 FAIL 판**이고
> `2e19eb01…` 이면 **`model_v03` weight 판**이다 (`PHASE4_VERIFICATION_LOG.md` §16 · §17).
> **`2e19eb01…` 은 STEP 1~3 을 그냥 통과하고 STEP 4 에서 `score` 불일치로 잡힌다.**

**배너가 깨져 보이면** baud/parity 문제다 → §8 C-1.
**배너가 아예 안 나오면** ELF 가 안 돌고 있다 → §8 C-2.

---

## 6. 단계 4 — STEP 1~5 판정표

### 6.1 STEP 별 한 줄 판정

| STEP | 무엇을 시험하나 | 화면에서 볼 핵심 한 줄 | 기대값 | 실패 시 의미 |
|:-:|---|---|---|---|
| **1** | PS ↔ AXI 배선 | `VERSION = 0x4e500101` | **`0x4e500101`** | AXI 주소/배선/GP0 문제. 또는 **옛 비트스트림 + 새 ELF** |
| **2** | 레지스터 read/write 경로 | `[OK]` × 13 | 13줄 전부 OK | wstrb / byte lane / 디코딩 문제 |
| **3** | 입력버퍼 write 경로 | `INBUF_ADDR = 8192` | `8192` | INBUF_DATA write 경로 문제 |
| **4** | **NPU 실제 추론** | `x/y/score/cycle` | `36 / 28 / 8 / 125845` | weight ROM 또는 datapath 문제 |
| **5** | 반복 안정성 | `cycle 범위: 125845 ~ 125845` | 32회 전부 동일 | 타이밍 마진/메타스테이빌리티 |
| **6** | PS CPU Baseline | `tick/sec`, `INT8 ... tick` | tick > 0 | 전역 타이머가 안 돈다. §6.7 |
| **7** | 어느 비트스트림인가 | `C 논리가 ... 비트스트림이다` | 구운 것과 일치 | 비트스트림/ELF 를 섞었다 |

> **STEP 1 이 `0x4e500100` 을 보여주면 비트스트림이 옛것이다.** ELF 는 새것이고
> 비트스트림만 안 바꾼 상태다. `results/npu_soc_cfull.bit` 을 다시 구워라.
> **STEP 2 의 `[OK]` 가 9 줄이면** 그것도 옛 ELF 다 (`a_soc_v01`).

> **STEP 6 은 이제 조용히 `0 us` 를 찍지 않는다.** 타이머가 멈춰 있으면
> `[FAIL] 전역 타이머가 돈다` 로 명시적으로 떨어지고 raw tick 을 같이 찍는다.
> `0 us` 가 보이던 옛 동작은 2026-08-28 에 고쳤다 (`PHASE4_VERIFICATION_LOG.md` §15.7.1).
> **그리고 그 명시 실패가 08-28 1 차 보드 시험에서 실제로 떴다.** 타이머를 켜는
> 수정까지 끝냈다 → §6.6 · 검증로그 **§16**. 새 ELF md5 `833eb0fb…` 인지 먼저 봐라.

### 6.2 STEP 1 — AXI 링크

| 화면 줄 | 기대 |
|---|---|
| `VERSION = 0x4e500101  (기대 0x4e500101)` | 두 값이 같아야 한다 |
| `[OK]   VERSION 일치 — AXI 배선 정상` | |

`0x4E50` = ASCII `"NP"`, `01` = major, `01` = minor.
minor 가 `00` 이면 **옛 비트스트림**이다 (CR A-003 구현 전). `.bit` 을 다시 구워라.
**여기서 `0x00000000` 이나 `0xffffffff` 가 나오면** 그 아래는 볼 필요 없다 → §8 D-1.

### 6.3 STEP 2 — 레지스터 왕복 (13줄 전부 `[OK]`)

| # | 줄 | 확인하는 것 |
|:-:|---|---|
| 1 | `SCRATCH 0xDEADBEEF 왕복` | 32bit write→read 그대로 |
| 2 | `SCRATCH 0x5A5A5A5A 왕복` | 비트패턴 바꿔서 한 번 더 |
| 3 | `SCORE_TH = +20` | `0x1C` 의 RW 필드 `[23:16]` |
| 4 | `SCORE_TH = -30 (signed)` | signed INT8 부호 확장 |
| 5 | `PT#1 PAN_CMD  (카메라 헤드)` | `0x20` |
| 6 | `PT#1 TILT_CMD (카메라 헤드)` | `0x24` |
| 7 | `PT#2 PAN2_CMD (레이저 헤드)` | `0x48` — Pan/Tilt 2 헤드 |
| 8 | `PT#2 TILT2_CMD(레이저 헤드)` | `0x4C` |
| 9 | `0x58 SERVO_POS_STAT RO` | write 해도 값이 안 바뀐다 |
| 10 | `0x5C CONTROL_STAT RO` | 〃 |
| 11 | `미정의 Offset(0x60) read 0 / write 무시` | 잘못 접근해도 Bus Error 안 남 |
| 12 | `CTRL.HW_START_EN = 1` | `CTRL[5]` 왕복 (Direct START 무장 bit) |
| 13 | `CTRL.HW_START_EN = 0 (기본값 복귀)` | 시험 끝나면 반드시 0 으로 돌아온다 |

> 5~10 은 **C 담당 레지스터**지만 창구(AXI 경로)는 A 책임이다.
> 여기 통과하면 C 가 나중에 붙일 때 레지스터 경로는 이미 검증된 상태가 된다.
>
> **9~13 은 2026-08-28 신규다** (CR A-003). A 단독 비트스트림에서는 9·10 이
> 둘 다 0 을 읽지만 그래도 `[OK]` 다 — RO 인지만 보기 때문이다.
> 11 이 `0x58` 이 아니라 **`0x60`** 인 것에 주의. `0x58` 은 이제 진짜 Register 다.

### 6.4 STEP 3 — Event Tensor 8192 byte 적재

| 화면 줄 | 기대 |
|---|---|
| `INBUF_ADDR = 8192  (기대 8192)` | 정확히 8192 |
| `[OK]   8192 byte 적재 완료, 포인터 정상` | |
| `[OK]   STATUS.ERROR 안 섰다` | 범위 초과 write 가 없었다 |

`INBUF_DATA(0x40)` 에 32bit 씩 2048번 쓰면 내부 포인터가 8192 가 된다.
**8192 가 아닌 다른 수가 나오면** write 가 일부 씹혔거나 포인터 폭 문제다 → §8 D-3.

### 6.5 STEP 4 — 실제 추론 ★ 이게 핵심

기대 화면:

```text
  [OK]   DONE 도달

           보드      시뮬(golden)
  valid  : 1         1
  x      : 36        36
  y      : 28        28
  score  : 43        43
  cycle  : 125845
  latency: 1.258 ms @100MHz

  [OK]   시뮬레이션과 완전 일치 — RTL 이 실물에서 재현됨
```

| 값 | 기대 | 근거 |
|---|---:|---|
| `valid` | **1** | score 43 > SCORE_TH 0 |
| `x` | **36** | heatmap cell (4,3) → `4*8+4 = 36` |
| `y` | **28** | `3*8+4 = 28` |
| `score` | **43** | case00 heatmap 최댓값. **8 도 127 도 아니다** — `8` 은 `model_v03`, `127` 은 v01 dummy 시절 값이다 |
| `cycle` | **125845** | `tb_npu_full` 실측과 동일 |
| `latency` | **1.258 ms** | 125845 / 100 MHz |

> **기준 벡터는 `test_vectors/case00` 이다** (`sw/test_tensor.h` 헤더 주석에 원본 경로가 찍힌다).
> **`model_v04_demo_masked_radius1_x1` 기준이다** (2026-08-30 통합, 검증로그 §17).
> `model_v03` 의 `score=8` 과 v01 dummy 의 `52 / 28 / 127` 은 둘 다 폐기된 값이다.
> `x` / `y` / `cycle` 은 v03 과 같고 **`score` 만 8 → 43 으로 바뀌었다.** 그래서 눈으로
> 훑으면 놓치기 쉽다. 반드시 `score` 를 확인해라.

### STEP 6 — PS CPU Baseline (신규, 2026-08-26)

`npu_test.c` 가 STEP 5 다음에 CPU 단독 추론을 돌리고 시간을 찍는다.
**이 두 줄이 UART 로그에 남아야 계획서의 PS CPU Baseline 항목이 닫힌다.**

```text
=== 6. PS CPU Baseline (NPU 미사용) ===
  CPU INT8 결과 : x=36 y=28 score=43 (기대 x=36 y=28 score=43)
  CPU FP32 결과 : x=36 y=28  (score 는 float 이라 생략)

  --- 타이머 상태 ---
  tick/sec    : _____
  반복 횟수   : ____
  INT8 __회 tick : _____
  FP32 __회 tick : _____
  [OK]   전역 타이머가 돈다 (INT8 구간 tick > 0)
  [OK]   전역 타이머가 돈다 (FP32 구간 tick > 0)

  --- Baseline (__ 회 평균) ---
  PS CPU INT8 : _____ us
  PS CPU FP32 : _____ us
  NPU         : ____ us  (125845 cycle @100 MHz, CYCLE_CNT 실측)
  speedup INT8 대비 : __.__x
  speedup FP32 대비 : __.__x
```

**2026-08-28 에 이 STEP 을 고쳤다** (`PHASE4_VERIFICATION_LOG.md` §15.7.1).

| 예전 | 지금 |
|---|---|
| 타이머가 멈춰 있으면 조용히 `0 us` | `[FAIL] 전역 타이머가 돈다` 로 명시 실패 |
| 반복 16 회 고정 | `0 < tick < 1e6` 이면 4 배씩 자동 증가 (최대 4096) |
| — | **`tick == 0` 이면 안 늘리고 바로 FAIL** (아래 참고) |
| NPU 기준값 `1258 us` 상수 | `CYCLE_CNT` 를 읽어 환산 (§35) |
| tick 값 안 보임 | raw tick 과 tick/sec 를 같이 출력 |

> **2026-08-28 1 차 보드 시험에서 이 STEP 이 실제로 FAIL 났다.**
> `tick/sec = 333333343` 은 정상인데 INT8/FP32 tick 이 둘 다 **0** 이었다.
> 원인은 SDT 의 xiltimer 가 `XTime_GetTime()` 만으로는 Global Timer 를
> **켜지 않는다**는 것이다. `sw/npu_test.c` 에 `usleep(1)` 한 줄을 넣어 고쳤다.
> 전말·대조실험은 `PHASE4_VERIFICATION_LOG.md` **§16**.
>
> 그때 초판 코드는 tick 이 0 이어도 반복을 4096 회까지 늘려서 **보드가 몇 분간
> 멈춘 것처럼 보였다.** 지금은 첫 측정이 0 이면 즉시 FAIL 로 끝내고 STEP 7 로 간다.
> **STEP 6 에서 오래 멈춰 있으면 옛 ELF(`1776134b…`)다.**

`[FAIL] 전역 타이머가 돈다` 가 또 뜨면 PC 에서 확인할 것:

```bash
arm-none-eabi-nm -an results/npu_test.elf | grep -E 'usleep|xtimerinit'
#   00102dfc T usleep
#   0010358c T xtimerinit     <- 이 두 줄이 없으면 타이머가 안 돈다
arm-none-eabi-objdump -s -j .init_array results/npu_test.elf
#   114008 d9041000 8c351000  <- 2 칸이어야 한다. 1 칸이면 constructor 가 빠졌다
```

> ⚠ **`-lxiltimer` 가 링크 줄에 있다는 것만으로 타이머가 돈다고 판단하지 마라.**
> 정적 라이브러리는 참조된 심볼이 든 `.o` 만 끌어온다. 1 차 시험 실패 원인이
> 정확히 이 착각이었다. 위 `nm` 두 줄로 확인해라.

`CPU INT8 결과` 가 기대값과 다르면 **시간 수치는 버려라.** 계산이 틀린 것이다.
호스트에서는 `cd sw && make cpu` 로 같은 정합성을 미리 확인할 수 있다 (21 check).

> **이 두 줄(`PS CPU INT8` / `PS CPU FP32`)은 아직 아무 데도 실측값이 없다.**
> B 가 준 x86 값(FP32 0.327 ms / INT8 0.727 ms)은 **PC 수치라 발표에 쓰면 안 된다.**

**동시에 보드 LED 를 본다:**

| LED | STEP 4 직후 상태 | 이유 |
|---|---|---|
| LD0 | 계속 깜빡임 | heartbeat |
| LD1 (busy) | **소등** | 추론이 1.258 ms 라 육안으로는 못 본다. 켜진 걸 못 봐도 정상 |
| **LD2 (target_valid)** | **점등 후 그대로 유지** | `target_valid` 는 레지스터라 다음 추론까지 값을 잡고 있다 |
| LD3 (irq) | 소등 | `npu_test.c` 는 `IRQ_EN` 을 안 켠다. 켜지면 오히려 이상 |

> **LD2 점등이 NPU 결과가 보드 LED까지 전달됐다는 육안 확인이다.** 별도 사진은 필수가 아니다.

### 6.6 STEP 5 — 32회 반복

```text
  cycle 범위: 125845 ~ 125845
  [OK]   전 회차 동일 결과
  [OK]   cycle 수 고정 (데이터 의존성 없음)
  32 회 실행, 실패 0 회
```

| 보는 곳 | 기대 | 아니면 |
|---|---|---|
| `cycle 범위` | **min == max == 125845** | 값이 흔들리면 클럭/타이밍 의심 |
| `실패 N 회` | **0** | 1회라도 실패면 마진 문제 |

Dense 구조라 cycle 수는 데이터에 의존하지 않는다. **흔들리면 안 된다.**

### 6.7 STEP 7 — 어느 비트스트림이 올라갔나 (신규, 2026-08-28)

`0x0C INPUT_STAT` / `0x58 SERVO_POS_STAT` / `0x5C CONTROL_STAT` 를 읽어서 찍는다.

```text
=== 7. C 통합 상태 (0x0C / 0x58 / 0x5C) ===
  INPUT_STAT     = 0x________
  SERVO_POS_STAT = 0x________
  CONTROL_STAT   = 0x________
  -> C 논리가 ... 비트스트림이다
```

| 세 값이 | 뜻 |
|---|---|
| 전부 `0x00000000` | **A 단독** `npu_soc.bit` 이다. FAIL 아님 |
| 값이 있음 | **전 기능** `npu_soc_cfull.bit` 계열이다 |

전 기능이면 Servo 위치 4 축, ACC_READY/TENSOR_READY/OVERRUN, HW_ARM/SW_ARM/ESTOP 을
한 줄씩 더 찍는다. FAIL 로 보는 건 두 가지뿐이다.

```text
[FAIL] LASER_EN = 0 (SW1 DOWN 이면 항상 0 이어야 한다)
       -> 1 이면 즉시 전원 차단. SW1(P15) 이 DOWN 인지 확인
[FAIL] CONTROL_STAT [31:17] = 0 (배선/비트스트림 정합)
       -> 배선이 틀렸거나 옛 비트스트림이다
```

### 6.8 최종 판정

```text
=============================================
 결과: PASS  (실패 0건)
=============================================
```

이 줄이 나오면 Phase 4 완료다. 프로그램은 `for(;;)` 로 멈춰 있다 (bare-metal 정상 동작).

---

## 7. 증거 수집 기준

| 시점 | 항목 | 저장 위치 | 필수 여부 |
|---|---|---|:-:|
| 현재 Phase 4 | UART 전체 출력 로그 | `results/board_uart_log.txt` | **필수** |
| B/C 최종 통합 후 | Event → NPU → Tracking → Pan/Tilt/Laser 전체 시연 영상 | 팀 제출 위치 | **최종 시연 시 필수** |

현재 A-only/A+C 자체시험에서는 사진·영상이 필요 없다. LD0/LD2는 시험 중 육안으로
확인하고 UART 완주 로그를 근거로 남긴다. 최종 영상은 `model_v04`, 실제 Event Source,
서보/안전 인터록까지 Closed-loop 검증한 뒤 한 번만 촬영한다.

---

## 8. 실패했을 때 — 증상별 진단표

### A. 전원 / USB 단계

| 코드 | 증상 | 원인 후보 | 조치 |
|---|---|---|---|
| **A-1** | LD13(PGOOD) 안 켜짐 | 전원 미공급 / JP6 위치 / SW4 OFF | JP6 를 USB 로, SW4 ON, 케이블 교체 |
| **A-2'** | `ttyUSB0` 이 사라지고 `ttyUSB1` 만 있음 | 정상. Vivado `hw_server` 가 FT2232 채널 A(JTAG)를 잡으면 커널 `ftdi_sio` 에서 떨어져 나간다 | 남은 쪽(`ttyUSB1`)이 UART 다. 그대로 쓴다 |
| **A-2** | `/dev/ttyUSB*` 안 생김 | 케이블이 충전전용 / 포트 오인 / 권한 | 데이터 케이블 사용, **J12(PROG-UART)** 확인, `dmesg \| tail` 로 FTDI 인식 확인, `dialout` 그룹 |

### B. Bitstream 단계

| 코드 | 증상 | 원인 후보 | 조치 |
|---|---|---|---|
| **B-1** | Auto Connect 에서 타깃 안 잡힘 | JP5 가 JTAG 아님 / hw_server 미기동 | JP5 를 **JTAG** 로, `hw_server` 재기동, USB 재연결 |
| **B-2** | **`ps7_init`/ELF 실행 뒤에도** LD0 이 안 깜빡임 | `ps7_init` 을 안 돌렸다 / FCLK reset 미해제 / 다른 bit 파일 | 먼저 §3.1 을 볼 것 — `.bit` 만 구운 단계면 소등이 정상이다. `ps7_init` 실행 여부 확인 → `results/npu_soc.bit` 재프로그램 → BD 재생성 (`vivado -mode batch -source ../sim/run_bd.tcl`) |
| **B-3** | LD0 이 **너무 빠르게/느리게** 깜빡임 | FCLK 가 100 MHz 가 아님 | BD 의 `PCW_FPGA0_PERIPHERAL_FREQMHZ = 100` 확인 |

### C. ELF 실행 단계

| 코드 | 증상 | 원인 후보 | 조치 |
|---|---|---|---|
| **C-1** | 글자가 깨져서 나옴 (`???`, `쀀`) | baud 불일치 | **115200-8-N-1**, flow control 없음으로 재설정 |
| **C-2** | 아무것도 안 나옴 | 포트를 잘못 골랐다 / ps7_init 안 함 / ELF 미로딩 | 다른 `ttyUSB` 로 바꿔보기 → `ps7_init` 실행 → `dow` 후 `con` 했는지 확인 |
| **C-3** | 배너만 나오고 멈춤 | STEP 1 에서 AXI read 가 hang | Address Editor 에서 `0x4000_0000` 인지 확인 → D-1 |

### D. STEP 단계 (여기부터가 진짜 설계 문제)

| 코드 | 증상 | 원인 후보 | 확인할 것 |
|---|---|---|---|
| **D-1** | `VERSION` 이 `0x00000000` | AXI read 는 되는데 디코딩이 안 됨 | BD Address Editor offset, `npu_regs.h` 의 `NPU_BASE_ADDR` |
| **D-1'** | `VERSION` 이 `0xffffffff` | 슬레이브 응답 없음 (SmartConnect 미연결) | BD 에서 `M_AXI_GP0 → npu_0/s_axi` 연결, `PCW_USE_M_AXI_GP0=1` |
| **D-2** | STEP 2 중 SCORE_TH 만 실패 | `0x1C` byte lane(wstrb) 처리 | `npu_axi.v` 의 `wstrb[2]` 분기 |
| **D-2'** | STEP 2 중 PT#2 만 실패 | `0x48`~`0x54` 디코딩 누락 | `npu_axi.v` 레지스터 맵 |
| **D-3** | `INBUF_ADDR` 이 8192 아님 | write 유실 또는 포인터 폭 | `r_inbuf_ptr` 이 **14 bit** 인지 (13 bit 면 2048 write 후 wrap) |
| **D-4** | `DONE` 이 안 옴 (`추론 완료 대기 실패`) | START 가 안 걸림 / 클럭 문제 | `STATUS` 값 출력 확인. `BUSY` 가 계속 1 이면 controller FSM 확인 |
| **D-5** | 좌표는 맞는데 `score` 만 다름 | requant / weight ROM 로딩 | 합성 시 `NPU_WEIGHT_DIR` 주입 여부 (`run_bd.tcl` 의 `verilog_define`) |
| **D-6** | `x/y` 가 전혀 다른 값 | weight `.mem` 이 bitstream 에 안 구워짐 | 합성 로그에서 `$readmemh` 경고 검색 |
| **D-7** | STEP 5 에서 `cycle 범위`가 흔들림 | 타이밍 마진 부족 | `results/bd_timing.rpt` 의 WNS 재확인 (현재 +0.782 ns) |

---

## 9. 이 시험이 증명하는 것 / 증명하지 않는 것

### 통과하면 실물에서 검증되는 경로

```text
PS ARM Cortex-A9
   ↓ AXI4-Lite (0x4000_0000)
AXI SmartConnect
   ↓
top_system / npu_axi   (레지스터 · INBUF write)
   ↓
NPU 입력 BRAM (8192 byte)
   ↓
npu_core : Conv1 → Conv2 → Conv3 → Conv4
   ↓
argmax_decoder (8×8 heatmap → target x/y/score)
   ↓
결과 레지스터 (0x14 / 0x18 / 0x1C / 0x10)
   ↓
PS 읽기 → UART 출력
```

### 증명하지 **않는** 것 — 반드시 같이 말할 것

| 항목 | 상태 | 왜 |
|---|---|---|
| 실제 표적 추적 정확도 | **`DEMO_ONLY` 범위만** | `model_v04_demo` 는 `DEMO_BLUE_01` 통제 시연 전용. 외부 Test 540 미평가. `d=7`(56 px) 표본 2 개 존재. 검증로그 §17.10.1 |
| **Live Runtime 전처리** | **미구현** | 이 모델은 PS Color Mask 를 요구한다. 정적 Golden 시험 PASS ≠ 실시간 시연. `docs/RUNTIME_COLOR_MASK_BLOCKER.md` |
| 이벤트 카메라 실물 입력 | **미검증** | C RTL/TB는 완료했지만 BD `src_*`는 0. PS→PL Bridge 미구현 |
| 서보/레이저 실물 동작 | **미검증** | C RTL은 통합했으나 주변장치·전원·실측값 대기 |
| PS 인터럽트 핸들러 | **미구현** | 폴링으로 충분 (1.26 ms). MVP 범위 밖 |
| C 통합 후 타이밍 | **검증 완료** | `c_control_v09` + CR A-003. 전 기능 100 MHz MET. 수치 정본은 `results/bd_timing_cfull.rpt` |

> **발표에서 이렇게 말하면 된다:**
> "NPU 하드웨어와 SoC 데이터 경로를 실보드에서 검증했고, 시뮬레이션 결과가
> bit-exact 로 재현됐다. C RTL 통합과 100 MHz 타이밍도 통과했다.
> PS Color Gate 가 통제된 파란 표적의 영역을 제한하고, FPGA INT8 NPU 가 마스킹된
> Event Tensor 에서 위치를 추론한다."
>
> **금지 표현** (`A_TO_B_V06_E4_DEMO_FINAL_APPROVAL_001.md` §3):
> FPGA NPU 단독으로 임의의 물체를 인식한다 / 외부 Test 에서 최종 성능이 검증됐다 /
> `model_v04 FINAL` 이 확정됐다 / 카메라부터 레이저까지 전 구간이 검증됐다

---

## 10. 통과 후 처리 결과

| # | 처리 | 파일 | 상태 |
|:-:|---|---|:-:|
| 1 | UART 완주 로그 보관 | `results/board_uart_log_v01_2026-08-24.txt` | [x] |
| 2 | 보드 결과표 기록 | `docs/PHASE4_VERIFICATION_LOG.md` §10 | [x] |
| 3 | `BITSTREAM`을 `board_verified`로 갱신 | `docs/integration_manifest.md` | [x] |
| 4 | A 보드 실동작 완료 반영 | `docs/TEAM_ROLE_PLAN.md` §17 | [x] |
| 5 | 상태 정정 이력 기록 | `docs/change_log.md` | [x] |
| 6 | 배포 사본 재생성 | `./tools/make_dist.sh` | [x] |

---

## 11. B 새 weight 가 온 뒤 다시 할 것 (재시험 절차)

> **2026-08-30 에 이 절차를 `model_v04_demo_masked_radius1_x1` 로 한 번 돌렸다.**
> 결과는 `PHASE4_VERIFICATION_LOG.md` §17. 아래는 다음 번(= B 최종 포장본)을 위한 절차다.
> **B 최종본이 오면 먼저 payload SHA 를 §17.9 표와 대조한다. 같으면 재빌드 불필요다.**

```bash
# 1) 전달물 SHA 검증 후 weights/*.mem, test_vectors/caseNN/*.hex 교체
#    ** 덮어쓰기 전에 weights/ 와 test_vectors/ 를 백업해라. git 이 안 지켜준다 **
python3 tools/pack_weights.py
python3 tools/gen_requant_tv.py
python3 tools/gen_test_tensor_c.py test_vectors/case00
python3 tools/gen_int8_weights_c.py
python3 tools/dump_fp32_weights.py

# 2) 전체 회귀
./sim/run_sim.sh                         # case00/01/02 전체
cd sw && make test && make arm && cd ..

# 3) 재빌드 — ** .bit 과 .elf 를 둘 다 굽는다 **
cd build
vivado -mode batch -source ../sim/run_bd.tcl                    # A 단독
vivado -mode batch -source ../sim/run_bd.tcl -tclargs -cfull    # 보드용 정식
cd ..
vitis -s sw/build_vitis_unified.py      # 이 머신은 통합 Vitis. classic 이면 xsct ../sw/build_vitis.tcl

# 4) 보드에서 이 문서 §3~§6 을 그대로 다시
```

`TEST_EXPECT_X/Y/SCORE` 가 바뀌므로 **STEP 4 기대값을 `sw/test_tensor.h` 에서 다시 읽어라.**
2026-08-30 현재는 `36 / 28 / 43` 이다.

> **weight 만 바뀌어도 `.bit` 을 다시 구워야 한다.** weight 는 `$readmemh` 로 BRAM INIT 에
> 들어가서 비트스트림에 박힌다. `.elf` 만 바꾸면 PL 은 옛 weight 로 계산하고
> STEP 4 가 `score` 불일치로 떨어진다. **`VERSION` 은 안 바뀌니 STEP 1 은 통과한다.**

---

## 12. A+C 통합 보드 시험 (2026-08-27 추가)

### 12.0 지금 당장 할 재시험 — 이 블록만 그대로 따라 하면 된다 (2026-08-30)

> **바뀐 것: `.bit` 과 `.elf` 가 둘 다 새것이다.** 옛 `.elf` 를 올리면 STEP 1 은 통과하고
> **STEP 4 에서 `score` 가 8 로 나와 FAIL 난다** (VERSION 이 안 바뀌었기 때문).

```bash
cd /home/nslee/workspace_ondevice_3/NPU_Project
md5sum results/npu_soc_cfull.bit results/npu_test.elf
# b6119c0402d77d615e59cc3333b03c7a  results/npu_soc_cfull.bit
# 833eb0fbadd7e92b8536d161cd604a18  results/npu_test.elf
```

**보드 준비 — 이것부터.**

```text
SW1 (P15) laser_arm_hw     ** DOWN (0) 유지 **
SW3       emergency_stop   DOWN
레이저 KY-008              연결하지 않는다
JP5                        JTAG
전원                       ON
```

**UART 로그를 먼저 열어라** (증거 파일이 된다). VS Code Serial Monitor 와 동시에 열지 마라.

```bash
python3 tools/uart_log.py            # -> results/board_uart_log.txt
# fuser -v /dev/ttyUSB1   <- 누가 잡고 있는지 확인
```

**xsdb — 한 줄씩 붙여넣어라. 여러 줄을 한꺼번에 붙이면 프롬프트가 안 돌아온다.**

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
dow $P/results/npu_test.elf
con
```

**UART 기대값 — STEP 1~7.**

```text
배너      golden x=36 y=28 score=43 (test_vectors/case00)
STEP 1    VERSION = 0x4e500101                     [OK]
STEP 2    Register 왕복 13 줄 전부                  [OK]
          (미정의 Offset 시험은 0x60 이다. 0x58/0x5C 는 진짜 RO Register)
STEP 3    INBUF_ADDR = 8192                        [OK]
STEP 4    valid=1  x=36  y=28  score=43            [OK]   <- ** score 43 **
          cycle=125845   latency 1.258 ms
          LD2 (target_valid) 켜진 채 유지
STEP 5    32 회 반복, cycle 125845~125845, 실패 0   [OK]
STEP 6    tick/sec = 333333343
          INT8 __회 tick > 0  /  FP32 __회 tick > 0        <- ** 둘 다 0 이면 FAIL **
          CPU INT8 결과 x=36 y=28 score=43         [OK]
          CPU INT8 __ us / CPU FP32 __ us          <- ** 이 숫자가 이번 시험의 목적 **
STEP 7    "C 논리가 있는 비트스트림이다"
          SERVO_POS_STAT = 0x80808080  (4 축 중립 128)
          LASER_EN = 0                             [OK]   <- 1 이면 즉시 전원 차단
최종      결과: PASS (실패 0건)
```

**끝나면 할 것.**

```text
1. results/board_uart_log.txt 로 완주 세션 로그를 저장한다.
   ** 2026-08-30 에 옛 v01 파일을 board_uart_log_v01_2026-08-24.txt 로 옮겨 뒀다.
      그러니 지금 board_uart_log.txt 는 없다. 새로 만들면 된다. 보존본은 지우지 마라 **
2. STEP 6 의 CPU INT8/FP32 us 실측값을 PHASE4_VERIFICATION_LOG.md §17.12 와
   integration_manifest.md 에 적는다. ** 보드에서 나온 숫자만 적는다 (§35) **
3. B 가 x86 에서 잰 0.327 ms / 0.727 ms 를 발표에 쓰지 마라. PC 수치다
```

> **이 시험이 증명하지 않는 것:** 실시간 추적. 이 벡터는 `test_tensor.h` 에 구워 넣은
> **고정 1 장**이다. §9 도 같이 봐라.

### 12.0.1 통과하면 다음은 Live 시연이다

STEP 1~7 이 PASS 하면 **`.elf` 만** 바꿔 올려서 실시간 경로로 넘어간다.
`.bit` 은 같은 `npu_soc_cfull.bit` 그대로다 — 다시 굽지 않는다.

```bash
md5sum results/live_tracker.elf
# cb23a4d4306c669d428663d4a8356ed7
```

```tcl
# 위 xsdb 블록에서 dow 줄만 바꾼다
dow $P/results/live_tracker.elf
con
```

첫 시험은 Golden 재현이라 **카메라가 없어도 된다**:

```bash
python3 tools/live_demo/camera_sender.py \
    --replay-hex test_vectors/case00/input_event.hex --port /dev/ttyUSB1
# 기대: RES seq=0 valid=1 x=36 y=28 score=43 cycle=125845 nz=43
```

전체 절차·기대값·한계는 **`docs/LIVE_RUNTIME_GUIDE.md`** 가 정본이다.

> **UART 를 두 곳에서 열지 마라.** Live 때는 `camera_sender.py` 하나만 연다.
> `tools/uart_log.py` 를 같이 켜면 둘 다 글자를 놓친다.

---


> 기록: `docs/PHASE4_VERIFICATION_LOG.md` §12 · **§13 (c_control_v09 반영본)**
> 이 절은 **§3~§6 을 다 통과한 뒤에** 한다. A 단독이 먼저다.
>
> **[갱신 2026-08-27] 구울 파일이 바뀌었다.** C 가 100 MHz 문제를 고쳐서
> 이제 **전 기능 `npu_soc_cfull.bit`** 을 굽는다. `_nortlim` 은 디버그 전용으로 강등.

### 12.1 어느 파일을 굽나 — 헷갈리면 여기만 봐라

| 목적 | `.bit` | 타이밍 | 굽기 |
|---|---|---|:---:|
| A 단독 (기존 §3~§6) | `results/npu_soc.bit` | +1.203 ns MET | O |
| **A+C 통합 전 기능** | **`results/npu_soc_cfull.bit`** | **+0.618 ns MET** | **O ← 이것** |
| A+C 런타임 SAFE_LIMIT 제외 | `results/npu_soc_cfull_nortlim.bit` | +0.929 ns MET | 디버그 전용 |

```bash
md5sum results/npu_soc_cfull.bit
# b6119c0402d77d615e59cc3333b03c7a   <- 이 값이어야 한다 (2026-08-30 01:42)
md5sum results/npu_test.elf
# 833eb0fbadd7e92b8536d161cd604a18   <- model_v04_demo 판 (2026-08-30 01:45)
```

> **`.bit` 과 `.elf` 를 반드시 같이 갱신해라. 이번엔 둘 다 새것이다.**
> weight 는 BRAM INIT 로 비트스트림에, 기대값은 `test_tensor.h` 로 ELF 에 들어간다.
> **`VERSION` 은 `0x4E50_0101` 그대로라 옛 조합이 STEP 1 에서 안 걸린다 —
> STEP 4 에서 `score` 불일치로 잡힌다.** 검증로그 §17.8
>
> 폐기된 md5: `.bit` `0c65413f…` `a2849669…` **`7209bd3f…`(model_v03 판)** /
> `.elf` `4854670d…` `6e03dba1…` `1776134b…`(STEP 6 타이머 FAIL 판)
> **`2e19eb01…`(model_v03 판)** / `_nortlim` `78607338…` `93b04019…` `658507e7…`

> **옛 지시를 봤다면 무시해라.** `c_control_v08` 시절엔 `npu_soc_cfull.bit` 이
> WNS -0.157 ns VIOLATED 라 "굽지 마라" 였고 `_nortlim`(md5 `4014f363...`)만
> 구울 수 있었다. C `c_control_v09` 로 해결됐다. 디스크의 `_nortlim` 도
> 새 RTL 로 재생성했으니 옛 md5 가 보이면 그건 낡은 파일이다.

`npu_test.elf` 는 A 단독 XSA 로 빌드한 것을 **양쪽 비트스트림에 그대로 쓴다.**
레지스터 맵과 PS7 설정이 같기 때문이다. (`833eb0fbadd7e92b8536d161cd604a18`)
전 기능 비트스트림에서는 **STEP 7 이 `0x58`/`0x5C` 를 읽어 C 논리 유무를 알려준다.**

### 12.2 굽기 전에 반드시 — SW1 을 DOWN 으로

```text
SW1 (P15) = laser_arm_hw   ** DOWN(0) 유지 **
SW3 (T16) = emergency_stop_hw
```

SW1 이 DOWN 이면 `laser_en` 이 어떤 조건에서도 0 이다. 광원 미장착 규약
(`docs/from_c/C_TO_A_REPLY_004.md` §2.2).

이중 방어가 더 있다.

```text
1. LASER_CTRL[1] (SW_LASER_ARM) reset 값 = 0
2. laser_interlock 은 전원 인가 후 Arm LOW 를 한 번 봐야 무장한다 (arm_seen_low)
3. 실제 광원 미장착
```

> **JD7/U14 에 KY-008 을 직접 물리지 마라.** C 안전조건 승인 전이다
> (`A_TO_C_V01_REQUEST_001.md` §6.2). 확인용으로는 LED 를 쓴다.

### 12.3 커넥터 (서보를 물릴 때만)

| 신호 | 핀 | 비고 |
|---|---|---|
| `servo_pwm[0]` PAN1 (카메라) | JD1 / T14 | |
| `servo_pwm[1]` TILT1 (카메라) | JD2 / T15 | |
| `servo_pwm[2]` PAN2 (레이저) | JD3 / P14 | |
| `servo_pwm[3]` TILT2 (레이저) | JD4 / R14 | |
| `laser_en` | JD7 / U14 | DRIVE 4 / SLEW SLOW |

```text
서보 전원은 외부 5~6 V. JD6 의 3.3 V 로 서보를 돌리지 마라.
외부 전원 GND 와 Zybo GND(JD5 / JD11)를 반드시 공통으로 묶는다.
```

### 12.4 판정표

| # | 확인 | 기대 | 못 맞으면 |
|---|---|---|---|
| C-0 | `.elf` md5 | **`833eb0fb…`** | 옛 ELF. `1776134b…` 면 STEP 6 tick 0 FAIL(§16), `2e19eb01…` 면 STEP 4 `score` 불일치(§17). §12.1 |
| C-1 | `.bit` md5 | **`b6119c04…`** | 잘못된 파일. `7209bd3f…` 는 `model_v03` 판이다. §12.1 |
| C-2 | LD0 heartbeat | `ps7_init` 후 깜빡임 | §3.1 지뢰 참고 |
| C-3 | `npu_test.elf` STEP 1~5 | A 단독과 **동일** | C 가 A 경로를 건드린 것. 즉시 보고 |
| C-4 | STEP 4 결과 | `x=36 y=28 score=43 valid=1 cycle=125845` | 〃 |
| C-5 | `laser_en` (JD7 에 LED) | **꺼져 있음** | SW1 이 UP 이 아닌지 확인. 그래도 켜지면 즉시 전원 차단 |
| C-6 | SW1 을 UP 으로 올려도 | **여전히 꺼짐** (`LASER_CTRL[1]=0` 이므로) | 즉시 보고 |
| C-7 | 서보 4채널 PWM | 중립 위치 (`POS_NEUTRAL=128` = 1.5 ms) | 전원/GND 공통 확인 |
| C-8 | STEP 7 첫 줄 | `C 논리가 있는 비트스트림이다` | A 단독 `.bit` 을 구웠다 |
| C-9 | STEP 7 `SERVO_POS_STAT` | 시뮬 기준 `0x80808080` (4 축 전부 중립 128) | 표적이 없으면 중립이어야 한다 |
| C-10 | STEP 7 `LASER_EN` 검사 | `[OK]` | **1 이면 즉시 전원 차단.** SW1 확인 |

**C-3 / C-4 가 핵심이다.** C 가 붙어도 NPU 결과가 A 단독과 한 글자도 달라지면 안 된다.
`INPUT_SRC=0` (PS/AXI 경로) 이므로 C 의 Event 경로는 아직 NPU 에 연결되지 않는다.

### 12.5 이 시험이 증명하지 않는 것

```text
X  C 의 Event Camera 경로 (src_* 가 BD 에서 0 으로 묶여 있다)
X  Tracking closed-loop  (표적이 없다)
X  레이저 실제 발사      (arm 이 막혀 있고 광원도 없다)
O  100 MHz 전 기능 MET   <- 해결됐다. 수치는 results/bd_timing_cfull.rpt 를 봐라
```

`src_*` 는 PS→PL Event Bridge (A 소유, 미구현) 가 있어야 하고,
나머지는 서보 하드웨어 + 전원 + C 실물 측정값이 있어야 진행된다
(`A_TO_C_V02_REQUEST_001.md`).
`tb_top_system_c` 가 시뮬레이션에서는 C Event 경로까지 전부 검증했다
(`PHASE4_VERIFICATION_LOG.md` §12.5). **보드 실증만 남았다.**
