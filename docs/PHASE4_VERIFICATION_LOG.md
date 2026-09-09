# Phase 4 검증 로그 — 전체 재빌드 및 보드 실측

> **담당:** A
> **실행일:** 2026-08-24
> **머신:** Linux / Vivado·Vitis 2024.2 (`/home/nslee/xilinx/…`, 소문자 경로)
> **목적:** 보드에 올릴 `npu_soc.bit` / `npu_test.elf` 를 **이 머신에서 처음부터 다시 만들고**,
> 그 과정의 모든 검증 결과를 근거파일과 함께 남긴다.
>
> **§35 준수** — 아래 표의 모든 수치는 이번 실행에서 나온 실측값이다.
> 각 항목마다 근거파일 경로를 같이 적었다.

---

## 0. 왜 다시 돌렸나

저장소를 이 머신에 새로 클론했다. 기존 `results/` 의 산출물은 **다른 PC(user7-B80KV)** 에서
만들어진 것이고, `results/npu_core_impl_*.rpt` 는 `use_dsp="yes"` 적용 **이전** 수치
(LUT 1373 / DSP 4 / WNS +0.266 ns) 가 남아 있었다.
문서 본문은 이미 갱신값(573 / 12 / +0.994)을 쓰고 있는데 **증거파일만 옛날 것**이라
§35 위반 상태였다. 그래서 이 머신에서 전부 재생성했다.

---

## 1. 실행 순서와 결과 요약

| # | 단계 | 명령 | 결과 | 근거 |
|:-:|---|---|:-:|---|
| 1 | RTL TB 6종 | `./sim/run_sim.sh` | **ALL PASS** | `build/xsim_*.log` |
| 2 | PS 드라이버 호스트 검증 | `cd sw && make test` | **PASS 45 check** | §3 |
| 3 | ARM 크로스컴파일 | `cd sw && make arm` | **PASS** | §3 |
| 4 | npu_core OOC 배치배선 | `vivado -source ../sim/run_impl.tcl` | **MET +0.994 ns** | `results/npu_core_impl_*.rpt` |
| 5 | top_system OOC 배치배선 | `vivado -source ../sim/run_impl_top.tcl` | **MET +0.302 ns** | `results/top_system_impl_*.rpt` |
| 6 | Block Design + Bitstream + XSA | `vivado -source ../sim/run_bd.tcl` | **MET +0.782 ns** | `results/bd_*.rpt` |
| 7 | BD + C stub (통합 측정) | `vivado -source ../sim/run_bd.tcl -tclargs -stub` | **MET +1.121 ns** | `results/bd_*_cstub.rpt` |
| 8 | Vitis ELF | **`vitis -s sw/build_vitis_unified.py`** | **BUILD OK** | `results/npu_test.elf` |
| 8A | npu_core 합성 리포트 갱신 | `vivado -source ../sim/run_synth.tcl` | **MET +1.455 ns** | `results/npu_core_*.rpt` |

**전 단계 rc=0.** 총 소요 09:54 ~ 10:10 (약 16분).

> 8번은 원래 `xsct ../sw/build_vitis.tcl` 이었는데 이 머신에서 실패한다. §8 참고.

---

## 2. 단계 1 — RTL Testbench 6종

```text
tb_npu_requant      3150 vector 전부 일치
tb_npu_pe            300 vector 전부 일치
tb_npu_conv_dense   Conv1 8192 byte 일치
tb_npu_full         Conv1/2/3/4 전부 golden 일치, Argmax (52,28) score=127
                    Latency 125,845 cycle = 1.258 ms @100 MHz
tb_npu_axi           84 check 전부 일치
tb_top_system        17 check 전부 일치 (CASE1 PS/AXI · CASE2 C 직결 둘 다)
########## ALL TB PASS ##########
```

`tb_npu_full` layer 별 누적 cycle (이번 실행 실측):

| Layer | 누적 cycle | 판정 |
|---|---:|:-:|
| Conv1 | 35,843 | 8192 byte 일치 |
| Conv2 | 81,415 | 4096 byte 일치 |
| Conv3 | 122,635 | 2048 byte 일치 |
| Conv4 | 125,775 | 64 byte 일치 |
| **Argmax 포함 전체** | **125,845** | **x=52 y=28 score=127 valid=1** |

> 지금 weight 는 **더미**다. 이 값은 "RTL 이 Python Golden 과 bit-exact 로 같다"는
> 뜻이지 실제 표적 정확도가 아니다.

---

## 3. 단계 2·3 — PS 소프트웨어 (보드 없이)

```text
$ cd sw && make test
 1. npu_init / VERSION
 2. Tensor 적재 — byte 순서 / 엔디안
 3. 추론 + DONE 폴링      valid=1 (x,y)=(52,28) score=127 cycle=125845
 4. BUSY 가 아니라 DONE 을 봐야 한다
 5. SCORE_TH — 0x1C 혼합 레지스터
 6. 오류 경로
 7. Pan/Tilt 2 헤드 레지스터 독립성
 8. 연속 프레임 반복 (32회)
 9. IRQ = IRQ_EN & DONE
[PASS] test_driver : 45 check 전부 일치

$ cd sw && make arm
[OK] ARM cross compile 통과 (cortex-a9)
```

ARM 툴체인은 Vitis 동봉본을 썼다.

```bash
export PATH=/home/nslee/xilinx/Vitis/2024.2/gnu/aarch32/lin/gcc-arm-none-eabi/bin:$PATH
```

호스트 목(`sw/sim/npu_mock.c`)이 내놓는 `(52,28,127,125845)` 가
RTL TB 결과와 같다 → **드라이버가 RTL 계약과 일치**한다.

---

## 4. 단계 4 — npu_core Out-of-Context 배치배선

`results/npu_core_impl_util.rpt` / `npu_core_impl_timing.rpt` (2026-08-24 09:56 재생성)

| 항목 | 이번 실측 | 교체 전 파일값 | 비고 |
|---|---:|---:|---|
| Slice LUT | **573** (1.08%) | 1373 | `use_dsp="yes"` 반영본 |
| Slice Register | **279** (0.26%) | 660 | |
| Block RAM Tile | **8** (5.71%) | 8 | RAMB36×4 + RAMB18×8 |
| DSP48 | **12** (5.45%) | 4 | PE 8개 전부 DSP 로 |
| WNS | **+0.994 ns** | +0.266 | 100 MHz MET |
| WHS | **+0.054 ns** | — | MET |
| Fmax | **111.0 MHz** | 102.7 | |

`All user specified timing constraints are met.`

> `sim/run_impl.tcl` 이 리포트를 `build/` 에만 쓰고 있어서 `results/` 가 옛날 값으로
> 남아 있었다. **이번에 `results/` 로 직접 쓰도록 고쳤다.** 같은 이유로
> `run_impl_top.tcl` 도 고쳤다.

---

## 5. 단계 5 — top_system Out-of-Context 배치배선

`results/top_system_impl_util.rpt` / `_timing.rpt` / `_critpath.rpt` (신규 생성)

| 항목 | 실측 |
|---|---:|
| Slice LUT | 1060 (1.99%) |
| Slice Register | 849 (0.80%) |
| Block RAM Tile | 8 (5.71%) |
| DSP48 | 12 (5.45%) |
| WNS | **+0.302 ns** (MET) |
| WHS | **+0.100 ns** (MET) |
| Fmax | 103.1 MHz |

> OOC 는 I/O 핀이 배치되지 않은 상태라 포트 경로가 비관적으로 잡힌다.
> **발표에 쓸 수치는 §6 의 BD(전체 시스템) 실측이다.** 이건 참고용이다.

---

## 6. 단계 6 — Block Design / Bitstream / XSA

`vivado -mode batch -source ../sim/run_bd.tcl` → rc=0 (09:57:15 ~ 09:59:42, 2분 27초)

### 6.1 Block Design 구성 확인 (로그 실측)

```text
ps7 (processing_system7)  --M_AXI_GP0--> axi_smc (AXI SmartConnect) --> npu_0/s_axi
ps7/FCLK_CLK0 (100 MHz)   --> npu_0/s_axi_aclk           단일 클럭 도메인
rst_ps7_100M/peripheral_aresetn --> npu_0/s_axi_aresetn
npu_0/irq   --> ps7/IRQ_F2P
npu_0/status_led[3:0] --> 외부 포트 led[3:0]
evt_we / evt_addr / evt_data / input_stat  <-- xlconstant 0  (C 미착수)
```

### 6.2 주소 맵 (로그 실측)

```text
/ps7/Data/SEG_npu_0_reg0   offset=0x40000000   range=0x00001000
```

`sw/npu_regs.h` 의 `NPU_BASE_ADDR = 0x40000000` / `NPU_ADDR_RANGE = 0x1000` 과 **일치**.

### 6.3 클럭 (`results/bd_timing.rpt` Clock Summary)

| Clock | Waveform | Period | Frequency |
|---|---|---:|---:|
| `clk_fpga_0` | {0.000 5.000} | **10.000 ns** | **100.000 MHz** |

### 6.4 리소스 / 타이밍 실측 — **발표에 쓸 수치는 이것**

`results/bd_util.rpt` / `results/bd_timing.rpt`

| 항목 | 실측 | 가용 | 사용률 |
|---|---:|---:|---:|
| Slice LUT | **1441** | 53200 | **2.71%** |
| Slice Register | **1392** | 106400 | **1.31%** |
| Block RAM Tile | **8** | 140 | **5.71%** |
| DSP48 | **12** | 220 | **5.45%** |
| Bonded IOB | 4 | 125 | 3.20% |
| **WNS** | **+0.782 ns** | — | MET |
| **WHS** | **+0.043 ns** | — | MET |

`BITSTREAM TIMING: MET`, 실패 endpoint 0 / 4296.

### 6.5 산출물

```text
results/npu_soc.bit   4,045,674 byte   md5 c853ac303d92183aa42b36993bfbcc91
results/npu_soc.xsa     429,780 byte   md5 76f0fbb414fd05c213e6f2cc7a7fefc3
```

> **이전 PC 에서 만든 것과 수치가 완전히 같다** (LUT 1441 / FF 1392 / WNS +0.782 / WHS +0.043).
> 즉 문서에 적혀 있던 값이 이 머신에서 그대로 재현됐다.

### 6.6 XSA 안에서 확인한 PS 설정

| 항목 | 값 | 뜻 |
|---|---|---|
| `PCW_FPGA0_PERIPHERAL_FREQMHZ` | **100** | FCLK_CLK0 = NPU 클럭 |
| `PCW_UART1_UART1_IO` | **MIO 48..49** | Zybo USB-UART 가 붙는 포트 |
| `PCW_UART1_BAUD_RATE` | **115200** | 터미널 설정과 일치해야 함 |
| `npu_0/irq → ps7/IRQ_F2P` | LEVEL_HIGH, 1 bit | 인터럽트 배선 존재 |

---

## 7. 단계 7 — C stub 포함 통합 측정

`vivado -mode batch -source ../sim/run_bd.tcl -tclargs -stub` → rc=0 (09:59:42 ~ 10:02:04)

`results/bd_util_cstub.rpt` / `bd_timing_cstub.rpt`

| 항목 | A 단독 | + C stub | 증가 |
|---|---:|---:|---:|
| Slice LUT | 1441 (2.71%) | **1785 (3.36%)** | +344 |
| Slice Register | 1392 (1.31%) | **1565 (1.47%)** | +173 |
| Block RAM Tile | 8 (5.71%) | 8 (5.71%) | 0 |
| DSP48 | 12 (5.45%) | 12 (5.45%) | 0 |
| Bonded IOB | 4 | 9 | +5 (servo_pwm 4 + laser_en) |
| WNS | +0.782 ns | **+1.121 ns** | 오히려 개선 |
| WHS | +0.043 ns | **+0.045 ns** | MET |

> **§35 주의 — 이 수치는 C 실물이 아니다.** `rtl/integration/c_module_stub.v` 는
> A 가 만든 자리표시자다. 발표·보고에는 §6.4 의 A 단독 수치를 쓴다.
> (WNS 가 stub 쪽이 더 좋은 건 배치 결과 차이일 뿐 의미 없다.)

---

## 8. 단계 8 — Vitis ELF

### 8.1 classic `xsct` 플로우는 이 머신에서 실패한다

```text
$ xsct ../sw/build_vitis.tcl
Error: --classic option is only supported by full Vitis installation.
Timeout while establishing a connection with Vitis
    (procedure "platform" line 456)
    "platform create -name npu_platform -hw ... -os standalone -no-boot-bsp"
```

`sw/build_vitis.tcl` 은 **classic Vitis IDE 컴포넌트**를 요구한다.
이 머신에는 통합(Unified) Vitis 만 설치돼 있다.

### 8.2 해결 — 통합 Vitis Python API 경로를 하나 더 만들었다

**신규 파일 `sw/build_vitis_unified.py`**

```bash
source /home/nslee/xilinx/Vitis/2024.2/settings64.sh
vitis -s sw/build_vitis_unified.py
```

같은 XSA / 같은 소스 / 같은 산출물 이름을 쓴다.
`build_vitis.tcl` 은 classic 이 설치된 PC 를 위해 그대로 남겨뒀다.

### 8.3 빌드 결과

```text
Platform Build Finished successfully.
  xpfm = build/vitis_ws/npu_platform/export/npu_platform/npu_platform.xpfm

Build Finished successfully
   text	   data	    bss	    dec	    hex	filename
  35721	     64	  22896	  58681	   e539	npu_test.elf

ELF OK -> results/npu_test.elf   (146,140 byte, md5 09a1275f9dd5c0daf89b167af696ca79)
```

컴파일러: `arm-none-eabi-gcc 13.3.0`, `-mcpu=cortex-a9 -mfpu=vfpv3 -mfloat-abi=hard -O1`

### 8.4 BSP 에서 확인한 것

| 항목 | 값 | 왜 중요한가 |
|---|---|---|
| `XPAR_NPU_0_BASEADDR` | **0x40000000** | `npu_test.c` 의 `#if` 검사가 통과했다 = `npu_regs.h` 와 XSA 가 같다 |
| `XPAR_NPU_0_HIGHADDR` | 0x40000fff | 4 KB |
| `STDOUT_BASEADDRESS` | **0xe0001000** (= PS UART**1**) | `xil_printf` 출력이 Zybo USB-UART 로 나간다 |
| UART 기본 baud | **115200** | 터미널 설정 |

### 8.5 남은 차이 — IRQ 번호는 이번 경로에서 컴파일 검증이 안 된다

통합 Vitis 2024.2 는 **SDT(System Device Tree)** 기반이라 `xparameters.h` 에
`XPAR_FABRIC_NPU_0_IRQ_INTR` 매크로를 만들지 않는다.
`npu_test.c` 의 IRQ 검사는 `#ifdef` 로 감싸여 있어 **조용히 건너뛴다.**

| 확인한 것 | 방법 | 결과 |
|---|---|---|
| irq 배선 존재 | XSA `npu_bd.hwh` | `npu_0/irq → ps7/IRQ_F2P`, LEVEL_HIGH |
| IRQ 번호 61 | Zynq-7000 표준 매핑 (`IRQ_F2P[0]` = SPI ID 61) | **컴파일 검증은 아님** |

Phase 4 는 인터럽트를 안 쓴다(`npu_test.c` 가 `IRQ_EN` 을 안 켬)므로 진행에 지장 없다.
PS 인터럽트 핸들러를 실제로 붙일 때 `xinterrupt_wrap.h` 방식으로 다시 확인한다.

---

## 8A. 부록 — npu_core 합성(배치배선 전) 리포트도 갱신

`results/npu_core_util.rpt` / `npu_core_timing.rpt` 도 `use_dsp="yes"` 이전 값
(LUT 1410 / DSP 4) 이 남아 있어서 같이 재생성했다. `sim/run_synth.tcl` 도 `results/` 로 쓰게 고쳤다.

| 항목 | 합성 추정 (이번) | 교체 전 파일값 |
|---|---:|---:|
| Slice LUT | **615** | 1410 |
| Slice Register | **279** | 660 |
| Block RAM Tile | 8 | 8 |
| DSP48 | **12** | 4 |
| WNS | **+1.455 ns** | — |

> 합성 추정(+1.455)과 배치배선 실측(+0.994)이 다르다. **실측을 쓴다.**

---

## 9. 스크립트 수정 내역 (이번 작업에서 바꾼 것)

| 파일 | 변경 | 이유 |
|---|---|---|
| `sim/run_sim.sh` | Vivado 탐색 후보에 `$HOME/xilinx/...` 추가 | 이 머신 설치 경로가 소문자 `xilinx` |
| `sim/run_impl.tcl` | 리포트 출력 경로를 `results/` 로 | `build/` 에만 쓰면 `results/` 증거가 낡는다 |
| `sim/run_impl_top.tcl` | 동일 | 동일 |
| `sim/run_synth.tcl` | 동일 | 동일 |
| `sw/build_vitis_unified.py` | **신규** | 통합 Vitis 전용 ELF 빌드 경로 |
| `tools/make_dist.sh` | `integration_manifest.md` 를 dist 에 포함 | §27 표는 B/C 와 대조해야 한다 |

**RTL · 드라이버 · 레지스터 맵은 한 줄도 안 고쳤다.** 스크립트 경로와 빌드 플로우만 손봤다.
그래서 §22(공유 인터페이스 변경 = CHANGE REQUEST 선행) 대상이 아니다.

---

## 9A. 문서에서 잡아낸 수치 불일치 1건

전 문서의 수치를 이번 실측과 대조하다가 **파생값 하나가 갱신에서 빠진 것**을 찾았다.

```text
전체 시스템 (bitstream)   WNS = +0.782 ns ,  Fmax 107.7 MHz    <- 서로 안 맞는다
```

`Fmax = 1000 / (10.000 − WNS)` 이므로

| WNS | Fmax |
|---|---:|
| +0.714 ns (v1.4 시절) | 107.7 MHz |
| **+0.782 ns (현재)** | **108.5 MHz** |

v1.5 에서 PT#2 레지스터 4개가 늘며 WNS 가 +0.714 → +0.782 로 갱신됐는데
**Fmax 를 같이 안 고쳤다.** 실측 WNS 는 이번 재빌드에서도 +0.782 로 동일하다.

`+0.782` 과 같은 줄에 있는 `107.7 MHz` 만 `108.5 MHz` 로 고쳤다 (7개 문서 11곳).
`change_log.md` 와 공통 지침 v1.4 이력 블록의 `+0.714 / 107.7` 은 **당시 기록이라 그대로 뒀다.**

> npu_core(111.0) / top_system(103.1) Fmax 는 재계산해도 문서값과 일치했다. 이 1건뿐이다.

---

## 10. 보드 실측 결과 — **PASS**

절차는 `docs/PHASE4_BOARD_TEST_GUIDE.md`.

```text
실행일    : 2026-08-24 14:34 (KST)
실행자    : A
보드      : Digilent Zybo Z7-20 (xc7z020clg400-1)   S/N 미기재
bitstream : results/npu_soc.bit   md5 c853ac303d92183aa42b36993bfbcc91
ELF       : results/npu_test.elf  md5 09a1275f9dd5c0daf89b167af696ca79
프로그램  : xsdb — rst -system / fpga -file / ps7_init / ps7_post_config / dow / con
UART      : /dev/ttyUSB1 115200-8-N-1  (tools/uart_log.py)
```

| 확인 항목 | 기대값 | 실측 | 판정 |
|---|---|---|:-:|
| LD13 (PGOOD) 점등 | 점등(빨강) | 점등 | ✅ |
| LD12 (DONE) 점등 | 점등(노랑) | 점등 | ✅ |
| LD0 heartbeat | 약 1.5 Hz | `ps7_init` 후 점멸 시작 | ✅ |
| STEP 1 `VERSION` | `0x4e500100` | `0x4E500100` | ✅ |
| STEP 2 `[OK]` 개수 | 9 | 9 | ✅ |
| STEP 3 `INBUF_ADDR` | 8192 | 8192 | ✅ |
| STEP 3 `STATUS.ERROR` | 안 섬 | 안 섬 | ✅ |
| STEP 4 `valid` | 1 | 1 | ✅ |
| STEP 4 `x` | 52 | 52 | ✅ |
| STEP 4 `y` | 28 | 28 | ✅ |
| STEP 4 `score` | 127 | 127 | ✅ |
| STEP 4 `cycle` | 125845 | 125845 (1.258 ms) | ✅ |
| STEP 4 직후 LD2 | 점등 유지 | 점등 유지 | ✅ |
| STEP 5 `cycle 범위` | 125845 ~ 125845 | 125845 ~ 125845 | ✅ |
| STEP 5 실패 횟수 | 0 / 32 | 0 / 32 | ✅ |
| 최종 줄 | `결과: PASS (실패 0건)` | `결과: PASS  (실패 0건)` | ✅ |

**결론: 보드 기능 판정 16/16 항목 통과.** `tb_npu_full` 의 golden
(`x=52 y=28 score=127 cycle=125845`) 이
실물 FPGA 에서 그대로 재현됐다. 시뮬레이션 ↔ 합성 ↔ 배치배선 ↔ 보드 전 구간이 일치한다.
cycle 이 32 회 전부 동일 = 데이터 의존 분기 없음, 타이밍 마진(WNS +0.782 ns) 충분.

### 10.1 증거 파일

```text
[x] results/board_uart_log_v01_2026-08-24.txt   UART 전체 출력 (14:34:02 세션이 완주본)
    <- 2026-08-30 보존 이름으로 옮겼다. 원래 이름은 board_uart_log.txt 였다.
       v04 재시험 로그가 board_uart_log.txt 로 새로 들어온다 (§17.12)
```

Phase 4 필수 증거는 UART 완주 로그다. LD0/LD2는 실행 중 육안 확인했고 별도 사진은
요구하지 않는다. 영상은 B/C 실제 모듈까지 통합한 뒤 **최종 시연 영상 1개**로 남긴다.
따라서 현재 사진·영상 부재는 Phase 4 완료를 막지 않는다.

### 10.2 재실행 방법 (재현용)

`ps7_init` 은 이미 돼 있으므로 CPU 만 다시 돌리면 된다. UART 창을 **먼저** 열고:

```tcl
stop
rst -processor
dow $P/results/npu_test.elf
con
```

### 10.3 이번에 걸린 함정 2개

| 증상 | 원인 | 대응 |
|---|---|---|
| `.bit` 굽고도 LD0 소등 | `FCLK_RESET0_N` 이 `ps7_init` 전까지 asserted → `hb_cnt` 0 고정 | 정상 동작이다. 가이드 §3.1 로 문서화 |
| `uart_log.py` 가 `device reports readiness to read but returned no data` 로 죽음 | 통합 Vitis(VS Code 기반)의 Serial Monitor 가 `/dev/ttyUSB1` 을 이미 점유 | 한쪽만 연다. 스크립트에 `exclusive=True` + 점유 프로세스 표시 + 자동 재연결 추가 |

xsdb 에 여러 줄을 한꺼번에 붙여넣으면 rlwrap 이 큐에 쌓아두고 프롬프트를 안 돌려준다.
**한 줄씩** 입력할 것.

---

# 11. B `model_v03` 통합 재검증 (2026-08-26)

> §1~§10 은 **v01 dummy weight** 기준 기록이다. 이 절부터가 B 실물 모델 기준이다.
> 골든 값이 바뀌었으므로 §10 의 보드 판정(`x=52 y=28 score=127`)은 **폐기**다.

## 11.1 입력 산출물

| | |
|---|---|
| 출처 | B repo `Project06_EventCamera` commit `5134b6f` |
| 버전 | `model_v03` / `weight_v03` / `golden_v03` / `testvec_v03` (`weights/scales.json`) |
| Base Spec | `common_v1.5` |

B 가 준 것: `conv{1..4}_weight_int8.mem`, `requant_M.mem`, `scales.json`,
`tiny_cnn_fp32_model_v03.pt`, `test_vectors/case{00,01,02}/` 각 6 파일.

A 가 만든 것: `w_bank0..7.mem` (`tools/pack_weights.py`, 각 770 라인 — 규정상 A 담당,
`handoff/B_TO_A_DELIVERY_SPEC.md:31`), `requant_tv.txt` (3150 case), `sw/test_tensor.h`.

## 11.2 형식·정합성 검증

| 검사 | 결과 |
|---|---|
| `scales.json` 레이어 표 ↔ `tools/npu_spec.py` `LAYERS` | 4 레이어 전부 일치 |
| `requant_M.mem` ↔ `scales.json` multiplier | `38226 / 58818 / 28102 / 22985` 일치 |
| `.hex` 줄 수 (input/conv1~4) | `8192 / 8192 / 4096 / 2048 / 64` 규격대로 |
| **FP32 checkpoint → INT8 재양자화 ↔ B `.mem`** | **5936 값 전부 일치** |

마지막 항목은 A 가 독립적으로 확인한 것이다. `tools/dump_fp32_weights.py` 로
checkpoint 에서 FP32 weight 를 꺼내고, `scales.json` 의 `weight_scale` 로
ties-away-from-zero 양자화 + clamp ±127 을 다시 적용해 B 의 `.mem` 과 대조했다.
**B 의 양자화 경로가 A 쪽에서 재현된다.**

## 11.3 RTL 회귀 — 3 케이스 × 6 TB = **18/18 PASS**

```bash
TV_DIR=../test_vectors/case00/ ./sim/run_sim.sh   # ALL TB PASS
TV_DIR=../test_vectors/case01/ ./sim/run_sim.sh   # ALL TB PASS
TV_DIR=../test_vectors/case02/ ./sim/run_sim.sh   # ALL TB PASS
```

| case | 성격 | RTL 결과 | `target_valid` | cycle |
|---|---|---|:--:|---:|
| case00 | 실제 표적 샘플 | `x=36 y=28 score=8` | 1 | 125845 |
| case01 | 합성 경계 텐서 (pad 검증용) | `x=4 y=4 score=126` | 1 | 125845 |
| case02 | 무표적 (zero input) | `x=4 y=4 score=0` | **0** | 125845 |

전부 Golden 과 레이어별(conv1~conv4) 완전 일치. 추론 지연은 데이터와 무관하므로
**125845 cycle = 1.258 ms @100 MHz 로 무변경**이다.

### 11.3.1 이 과정에서 A TB 버그 하나를 잡았다

TB 3 곳이 `target_valid = 1` 을 **상수로** 기대하고 있었다.
case02 는 `score=0` 이라 `SCORE_TH=0` 에서 `valid=0` 이 정답인데 거짓 FAIL 이 났다.

RTL 은 처음부터 옳았다 — `rtl/npu/argmax_decoder.v:76`:

```verilog
target_valid <= (best > $signed({score_th[7], score_th}));
```

고친 곳:

| 파일 | 내용 |
|---|---|
| `tb/npu/tb_npu_full.v` | 기대값을 `(exp_score > $signed(score_th))` 로 |
| `tb/integration/tb_top_system.v` | `TARGET_VALID` 검사를 `(exp_score > 0)` 로 |
| `tb/integration/tb_top_system.v` | `CASE1 STATUS clean` 기대값 `0x8` → `(exp_score>0) ? 0x8 : 0x0` |

세 번째는 처음에 놓쳐서 case02 가 `1/17 불일치` 로 떨어졌다.
`STATUS` 의 bit3 은 level 신호라 DONE/ERROR 를 W1C 한 뒤에도 남는데,
무표적이면 그것도 0 이 되는 게 맞다.

**규격·RTL 은 손대지 않았다. TB 만 고쳤다.**
B 가 `case02` 를 무표적 벡터로 준 덕분에 드러난 문제다.

## 11.4 PS 소프트웨어

| 검사 | 명령 | 결과 |
|---|---|---|
| 드라이버 단위시험 | `cd sw && make test` | **45 check PASS** (v03 헤더로 `x=36 y=28 score=8`) |
| CPU Baseline 정합성 | `cd sw && make cpu` | **21 check PASS** |
| ARM 크로스컴파일 | `cd sw && make arm` | cortex-a9 통과 (`cpu_baseline.c` 포함) |

### 11.4.1 PS CPU Baseline 신규 구현

계획서 §4.1 의 `PS CPU FP32 Baseline` / `PS CPU INT8 Baseline` 항목이다.
**측정 주체를 B → A 로 옮겼다** (보드가 A 에게 있다. `change_log.md` 2026-08-26).

| 파일 | 역할 |
|---|---|
| `sw/cpu_baseline.{c,h}` | Cortex-A9 단독 추론. INT8 / FP32 두 경로 |
| `sw/sim/test_cpu_baseline.c` | 호스트 정합성 시험 (레이어별 전량 비교) |
| `tools/gen_int8_weights_c.py` | `.mem` → `sw/int8_weights.h` |
| `tools/dump_fp32_weights.py` | checkpoint → `sw/fp32_weights.h` (torch 불필요) |
| `sw/npu_test.c` step 6 | 보드 실측. UART 로 us 단위 출력 |

INT8 경로는 Golden 과 **bit-exact** 다. 3 케이스 × (conv1~4 전량 + x/y/score) = 21 check.

```
=== case00 ===   INT8 : x=36 y=28 score=8     (golden x=36 y=28 score=8)
=== case01 ===   INT8 : x=4  y=4  score=126   (golden x=4  y=4  score=126)
=== case02 ===   INT8 : x=4  y=4  score=0     (golden x=4  y=4  score=0)
[PASS] test_cpu_baseline : 21 check 전부 일치
```

FP32 경로도 세 케이스 모두 같은 argmax 위치를 냈다 (score 는 float 이라 값이 다르다 — 정상).

**남은 것: 보드에서 시간 재기.** 그 값이 나오기 전까지 Baseline 은 `[진행중]` 이다.
B 가 잰 x86 값(FP32 0.327 ms / INT8 0.727 ms, `model_v03_latency.json`)은
`environment.processor = x86_64` 라 **발표에 쓸 수 없다.**

## 11.5 배치배선 재측정 (2026-08-26)

weight ROM 내용이 바뀌었으므로 §35 에 따라 다시 쟀다.

### 11.5.1 npu_core Out-of-Context — `results/npu_core_impl_*.rpt`

| | v01 dummy (§4) | **v03** |
|---|---:|---:|
| LUT | 573 | **574** |
| FF | 279 | **279** |
| BRAM | 8 | **8** |
| DSP | 12 | **12** |
| WNS | +0.994 ns | **+1.006 ns** |
| WHS | +0.054 ns | **+0.100 ns** |

ROM 의 깊이·폭이 그대로라 구조는 안 바뀌고 내용만 바뀐다. LUT +1 이 전부다.
Fmax = 1000 / (10 − 1.006) = **111.2 MHz**.

### 11.5.2 top_system Out-of-Context — `results/top_system_impl_*.rpt`

LUT **1060** / FF **849** / BRAM **8** / DSP **12** / WNS **+0.270 ns** / WHS **+0.048 ns**.
100 MHz MET.

## 11.6 Block Design / Bitstream / XSA / ELF 재생성

`weights/w_bank*.mem` 이 `npu_weight_rom.v` 의 `$readmemh` 로 **elaboration 때** 읽히므로
weight 가 바뀌면 비트스트림을 반드시 다시 구워야 한다.

```bash
cd build
vivado -mode batch -source ../sim/run_synth.tcl
vivado -mode batch -source ../sim/run_bd.tcl
vivado -mode batch -source ../sim/run_bd.tcl -tclargs -stub
cd .. && vitis -s sw/build_vitis_unified.py
```

### 11.6.1 리소스 / 타이밍 — **발표에 쓸 수치는 이것**

| 항목 | A 단독 | + C stub (자리표시자) | v01 dummy 대비 |
|---|---:|---:|---|
| Slice LUT | 1441 (2.71%) | 1785 (3.36%) | 동일 |
| Slice Register | 1392 (1.31%) | 1565 (1.47%) | 동일 |
| Block RAM Tile | 8 (5.71%) | 8 (5.71%) | 동일 |
| DSP48 | 12 (5.45%) | 12 (5.45%) | 동일 |
| WNS | **+0.842 ns** | +0.919 ns | +0.782 → +0.842 |
| WHS | **+0.066 ns** | +0.044 ns | +0.043 → +0.066 |

근거: `results/bd_util.rpt` · `bd_timing.rpt` · `bd_util_cstub.rpt` · `bd_timing_cstub.rpt`

**리소스가 한 자리도 안 움직인 것이 정상이다.** weight ROM 은 깊이 770 × 8 뱅크로
고정돼 있고 내용만 바뀌었다. 타이밍이 소폭 움직인 것은 ROM 내용에 따라
합성기가 LUT 초기값을 다르게 채우기 때문이다. 둘 다 100 MHz MET.

### 11.6.2 산출물 지문

> ⚠ **아래 md5 는 폐기다.** 그 뒤로 RTL 이 여러 번 바뀌어 전량 재생성했다.
> **현재값은 §15.5 다.** 이 표로 파일을 검증하면 "손상됐다" 로 오판한다.

| 파일 | 크기 | md5 |
|---|---:|---|
| `results/npu_soc.bit` | 4,045,674 | `e0e008cabb2f5eaf61baca85ed520f8b` |
| `results/npu_soc.xsa` | 427,732 | `364757e1dbb349ca55f29d3c6c0f365a` |
| `results/npu_test.elf` | 217,672 | `4854670d5bea9d1aa4d0de0d8e67d35a` |

`.elf` 가 146,140 → 217,672 로 커졌다. `cpu_baseline.c` 의 FP32 중간버퍼
(`float[8192]` × 2 = 64 KB) 때문이고 bss 라 DDR 에 잡힌다.
`arm-none-eabi-size` 기준 `text 69497 / data 68 / bss 104828`.

### 11.6.3 걸린 함정 — 통합 Vitis(SDT) 에 `xtime_l.h` 가 없다

`sw/npu_test.c` step 6 이 시간을 재려고 `xtime_l.h` 를 include 했더니 ELF 빌드가 죽었다.

```
npu_test.c:35:10: fatal error: xtime_l.h: No such file or directory
```

SDT 플랫폼 include 디렉터리에는 `xiltimer.h` / `xtimer_config.h` 가 대신 들어 있다.

| | classic Vitis | 통합 Vitis (SDT) |
|---|---|---|
| 헤더 | `xtime_l.h` | `xiltimer.h` + `xtimer_config.h` |
| `XTime` | 있음 | `typedef u64 XTime` (`xiltimer.h:147`) |
| `XTime_GetTime` | 있음 | 있음 (`xiltimer.h:177`) |
| `COUNTS_PER_SECOND` | 있음 | `xtimer_config.h:15` |

`#ifdef SDT` 로 갈랐다. 통합 Vitis 가 `-DSDT` 를 넣어준다 (컴파일 로그에서 확인).

**추가 함정 하나 더:** SDT 쪽 정의가 괄호가 없다.

```c
#define XSLEEPTIMER_FREQ    XPAR_CPU_CORE_CLOCK_FREQ_HZ/2
#define COUNTS_PER_SECOND   XSLEEPTIMER_FREQ
```

곱셈·나눗셈에 그대로 넣으면 결합 순서가 어긋난다. `((unsigned long long)(COUNTS_PER_SECOND))`
로 감싸서 쓴다. 실제 값은 `666666687 / 2 = 333,333,343 Hz`.

## 11.7 아직 안 끝난 것

> **이 표는 2026-08-26 시점 기록이다. 현재 상태는 §17.7 을 봐라.**
> 아래 `score=8` 은 `model_v03` 값이고 2026-08-30 에 **`score=43`** 으로 바뀌었다.

| 항목 | 상태 | 필요한 것 |
|---|---|---|
| 보드 기능 판정 16/16 | **[대기]** | 보드. 당시 기대값 `x=36 y=28 score=8 valid=1 cycle=125845` (**폐기 → §17**) |
| PS CPU FP32/INT8 Baseline 실측 | **[대기]** | 보드. `npu_test.c` step 6 이 UART 로 찍는다 |
| `results/board_uart_log.txt` | **[폐기 후 재생성]** | v01 dummy 값이라 근거로 못 쓴다. 2026-08-30 에 `board_uart_log_v01_2026-08-24.txt` 로 보존 이동 |
| `SCORE_TH` 확정 | **[대기]** | B 회신. 현재 규격 기본값 `0` 유지 |
| 무표적 안전판정 | **[미해결]** | 현재 모델로는 불가. `A_TO_B_V03_REQUEST_001.md` §2 참조 |
| C stub → C 실물 교체 | **[C 대기]** | `results/bd_*_cstub.rpt` 는 자리표시자 수치다 |

---

# 12. C 실물 통합 (2026-08-27)

> ## ⚠ 이 절의 타이밍 수치와 산출물 지문은 **폐기됐다**
> `c_control_v08` (C repo `fa85a259`) 기준이다.
> 같은 날 C 가 `c_control_v09` (`0daa431`) 로 고쳤고 A 가 재측정했다.
> **현재값은 §13 이다.** 특히 다음 3 가지가 §13 에서 뒤집혔다:
>
> | §12 에 적힌 것 | §13 의 현재값 |
> |---|---|
> | BD `-cfull` WNS **-0.157 VIOLATED** | **MET** (수치는 §15.4 가 정본) |
> | `npu_soc_cfull.bit` = **굽지 마라** | **보드용 정식** (md5 는 §15.5) |
> | 보드용은 `_nortlim` | `_nortlim` 은 **디버그 전용으로 강등** |
>
> 이 절은 "무엇이 왜 문제였나"의 근거로만 읽어라.

> 대상 C 커밋 `fa85a259eaa6bc64e1fcda23f2ae348d1dd38c08` (`kimdk1005-collab/NPU_Project`)
> C 버전 `C_EVENT=c_event_v04` / `C_CONTROL=c_control_v08` / `INTERFACE=ifc_v0.5`
> 요청서: `A_TO_C_V01_REQUEST_001.md` · 변경요청: `docs/CHANGE_REQUEST_A_003_c_integration.md`

## 12.1 무엇을 가져왔고 무엇을 안 가져왔나

C 저장소를 clone 해서 **한 글자도 안 고치고** 복사했다 (공통 지침 §5.4).

| 가져온 것 | 경로 | md5 |
|---|---|---|
| `event_adapter.v` | `rtl/event/` | `38c263266df76b61b7f3ccbb102d59a6` |
| `event_accumulator.v` | `rtl/event/` | `6a3488b09b35d77e9acc4dfd037a5219` |
| `c_event_control_top.v` | `rtl/control/` | `3553d07003ea44c711128e3302b7c14e` |
| `dual_head_control.v` | `rtl/control/` | `2d9ecdff7c5ca59e9b298f1cfc99e6d5` |
| `laser_head_controller.v` | `rtl/control/` | `ec5fcf5e5dd8c241a6c4c3a9353e9295` |
| `laser_interlock.v` | `rtl/control/` | `2b532426c6a17a30e740e8597c71c44a` |
| `servo_pwm.v` | `rtl/control/` | `66849483d578ce9fa583a00566570eee` |
| `tracking_controller.v` | `rtl/control/` | `1274f1f728079867b864701de91377d3` |
| TB 10 종 | `tb/event/` `tb/control/` | — |
| C 회신 문서 8 종 | `docs/from_c/` | — |
| Handoff | `handoff/C_EVENT_CONTROL_HANDOFF.md` | — |

**안 가져온 것**: `board_io.v` / `dual_head_board_io.v` / `ky008_laser_board_io.v` /
`laser_board_io.v` / `clock_125_to_100.v` — C 단독 브링업용 top 이라 A 통합 top 과 핀이
충돌한다. `sim/run_xsim.sh` 도 안 가져왔다 (`/opt/tools/Xilinx/...` 절대경로가 박혀 있고
A 는 `sim/run_sim.sh` 를 쓴다).

**모듈 이름 충돌 0 건.** A 12 개 / C 14 개 전부 겹치지 않는다 (`comm -12` 로 확인).

## 12.2 A 가 새로 만든 것 (A 소유)

| 파일 | 역할 |
|---|---|
| `rtl/integration/top_system_c.v` | A+C 통합 top. `top_system` 을 **감싼다** (안 고친다) |
| `tb/integration/tb_top_system_c.v` | A/C end-to-end TB. 25 check |
| `constraints/zybo_z7_20_cfull.xdc` | JD 핀 + SW1/SW3 |
| `constraints/top_system_c_ooc.xdc` | OOC 타이밍 제약 |
| `sim/run_impl_cfull.tcl` | `top_system_c` OOC 배치배선 |
| `sim/run_bd.tcl` `-cfull` / `-nortlim` | 통합 비트스트림 |
| `docs/CHANGE_REQUEST_A_003_c_integration.md` | §22 변경요청 (0x58/0x5C, Direct START, Window) |

### 왜 `top_system` 을 안 고치고 감쌌나

1. `top_system` 은 A 단독 bring-up 경로(비트스트림/XSA/ELF)의 기준이다. 포트를 바꾸면
   Block Design 과 `tb_top_system` 이 같이 깨진다.
2. C 실물이 붙어도 A 단독 회귀가 그대로 남아 있어야 문제가 A 쪽인지 C 쪽인지 갈린다.
   실제로 이번 통합 후에도 `tb_top_system` 17 check 가 그대로 통과한다.
3. 레지스터 맵을 한 비트도 안 건드렸으므로 §22 CHANGE REQUEST 없이 진행할 수 있었다.

## 12.3 START 소유권 — PS-managed 로 갔다

C 가 제시한 두 방식 중 (b) 를 골랐다 (`docs/from_c/C_TO_A_REPLY_004.md` §3).

```text
(a) Direct     : npu_start = INPUT_SRC ? tensor_start : axi_start_pulse
                 -> npu_axi CTRL 의미 변경 + top_system 포트 추가 = §22 대상
(b) PS-managed : PS 가 INPUT_STAT.TENSOR_READY(bit1) 폴링 -> CTRL.START
                 -> 레지스터 맵 변경 0
```

(b) 로 골라서 A 단독 회귀가 안 깨졌다. `tensor_start` 는 (a) 대비용으로 wrapper 포트에
빼 뒀다. (a) 는 `CHANGE_REQUEST_A_003` §2 로 올렸고 상태는 **[대기]** 다.

> **PS 지연 예산**: TENSOR_READY 를 본 뒤 한 Event Window(33.333 ms) 안에 START 를
> 써야 한다. 그보다 늦으면 다음 Window 전송이 추론 중에 겹칠 수 있다.
> 실제 PS 폴링 주기는 us 단위라 여유가 4 자리 수다.

## 12.4 RTL 회귀 — **16 TB × 3 case = 48/48 PASS**

```bash
./sim/run_sim.sh                                  # flat (= case00)
TV_DIR=../test_vectors/case01/ ./sim/run_sim.sh
TV_DIR=../test_vectors/case02/ ./sim/run_sim.sh
```

| 묶음 | TB | 결과 |
|---|---|---|
| A NPU | `tb_npu_requant` 3150 / `tb_npu_pe` 300 / `tb_npu_conv_dense` / `tb_npu_full` | PASS |
| A 통합 | `tb_npu_axi` 84 / `tb_top_system` 17 | PASS (C 통합 후에도 무변경) |
| C event | `tb_event_adapter` / `tb_event_accumulator` / `tb_event_pipeline` | PASS |
| C control | `tb_servo_pwm` / `tb_tracking_controller` / `tb_laser_head_controller` / `tb_laser_interlock` / `tb_dual_head_control` / `tb_c_event_control_top` | PASS |
| **A/C 통합** | **`tb_top_system_c` 25 check** | **PASS** |

### C TB check 수 — 두 숫자를 헷갈리지 마라

| 어디서 | TB | `[PASS]` check | 비고 |
|---|---:|---:|---|
| **C 저장소 clone (A PC)** | 13 | **287** | C 보고 수치와 일치. 독립 재현 완료 |
| **A 저장소 이식본** | 9 | **213** | `./sim/run_sim.sh` 로 매번 돈다 |
| 차이 | 4 | 74 | 아래 |

이식 안 한 4 종 (DUT 를 안 가져왔다. §12.1 참고).

```text
tb_board_io              19 check   DUT board_io.v              (C 단독 브링업 top)
tb_dual_head_board_io    36 check   DUT dual_head_board_io.v    (동일)
tb_ky008_laser_board_io  19 check   DUT ky008_laser_board_io.v  (동일)
tb_servo_pwm_sweep        0 check   self-check 없는 파형 관찰용
                        --------
                         74 check
```

**A 저장소 회귀에서 나오는 숫자는 213 이다.** 발표에 287 을 쓰려면
"C 저장소 기준" 이라고 같이 적어야 한다 (§35).
`[FAIL]` 0 건은 두 경우 모두 동일하다.

## 12.5 `tb_top_system_c` — 이게 이번 통합의 핵심 증거

기존 `tb_top_system` 은 A 가 `evt_*` 를 직접 흔들었다. 이번엔 **C 모듈이 만든다.**

```text
src_* -> event_adapter -> event_accumulator -> evt_*
      -> top_system Input Mux(INPUT_SRC=1) -> npu_core -> RESULT_*
```

TB 는 `test_vectors/*/input_event.hex` 의 카운트를 그대로 재생하는 최소 이벤트열을
만들어 넣는다 (`addr=(pol<<12)|(y<<6)|x` 값이 N 이면 그 좌표 이벤트 N 회).
같은 좌표 연속 입력이라 C 의 RMW forwarding 경로도 같이 밟힌다.
`SENSOR_W/H=64` 로 두어 Binning 을 항등으로 만들었고 (Binning 자체 정확도는
C 의 `tb_event_adapter` 가 4 해상도 전 좌표를 훑어 검증한다), `WINDOW_SRC=1` 로
Window 경계를 TB 가 잡는다.

| case | 주입 이벤트 | NPU 입력버퍼 8192 B | 결과 | golden |
|---|---:|---|---|---|
| case00 | 281 | 전량 일치 | `X=36 Y=28 score=8 valid=1 cycle=125845` | 일치 |
| case01 | 16,029 | 전량 일치 | `X=4 Y=4 score=126 valid=1 cycle=125845` | 일치 |
| case02 | 0 | 전량 일치 | `X=4 Y=4 score=0 valid=0 cycle=125845` | 일치 |

각 case 에서 프레임 2 회 반복해도 동일 (ping-pong 버퍼 0 초기화 확인). `OVERRUN=0`.

안전 검사도 같이 본다.

```text
laser_arm_hw=0 인 동안 laser_en 은 전 구간 0        (fail-closed)
LASER_CTRL[1] SW_ARM 을 1 로 올려도 laser_en 0
CONTROL_STAT  HW_ARM=0 / SW_ARM=1 / ESTOP=0 / LASER_EN=0
```

## 12.6 배치배선 실측 — **타이밍 문제 1 건 발견**

### 12.6.1 `top_system_c` OOC (`sim/run_impl_cfull.tcl`)

| 조건 | LUT | FF | BRAM | DSP | WNS | WHS | 판정 | 근거 |
|---|---:|---:|---:|---:|---:|---:|:---:|---|
| 기본 전략 | 1871 | 1620 | 12 | 18 | **-0.248** | +0.052 | **VIOLATED** | `top_system_c_impl_*.rpt` |
| `-explore` | 1871 | 1620 | 12 | 18 | +0.035 | +0.100 | MET (여유 0.35%) | `top_system_c_explore_*.rpt` |
| `-nortlim` | 1790 | 1553 | 12 | 18 | **+0.306** | +0.058 | **MET** | `top_system_c_impl_nortlim_*.rpt` |

### 12.6.2 Block Design / Bitstream (`sim/run_bd.tcl -cfull`)

| 빌드 | LUT | FF | BRAM | DSP | IOB | WNS | WHS | 판정 | 근거 |
|---|---:|---:|---:|---:|---:|---:|---:|:---:|---|
| A 단독 (기존) | 1441 | 1392 | 8 | 12 | — | +0.842 | +0.066 | MET | `bd_*.rpt` |
| `-cfull` | 2204 | 2066 | 12 | 18 | 11 | **-0.157** | +0.038 | **VIOLATED** | `bd_*_cfull.rpt` |
| `-cfull -nortlim` | 2136 | 2001 | 12 | 18 | 11 | **+0.835** | +0.040 | **MET** | `bd_*_cfull_nortlim.rpt` |

### 12.6.3 원인 — C `dual_head_control.v` 의 runtime SAFE_LIMIT 조합 cone

OOC 와 BD 둘 다 같은 경로다.

```text
Source      : q_safe_limit2_reg[19 또는 22]/C            (AXI 0x50 SAFE_LIMIT2)
Destination : u_c/u_dual_head_control/u_laser_interlock/{confirm,on}_count_reg[*]/D
Logic Levels: 14  (CARRY4=3 LUT3=1 LUT4=1 LUT5=3 LUT6=5 MUXF7=1)
Data Path   : 10.195 ns  (logic 3.650 / route 6.545 = 63% 가 배선)

runtime_limit_values_ok (8쌍 x 2 = 16 항 비교)   dual_head_control.v:116-124
  -> runtime_limits_active
  -> pan1_min_eff .. tilt2_max_eff  (8개 mux)
  -> clamp_u8
  -> laser_interlock.qualification_inputs_ok
  -> confirm_count / on_count
```

이 cone 하나가 **WNS 0.554 ns (OOC) ~ 0.992 ns (BD) / LUT 68~81 개**를 먹는다.
`rtl/control/` 은 C 소유라 A 가 못 고친다 (§5.4).
→ **`A_TO_C_V01_REQUEST_001.md` 요청 1 로 올렸다.** 상태 **[대기]**

### 12.6.4 A 가 한 우회

`top_system_c.v` parameter `RUNTIME_LIMIT_SUPPORT` (기본값 **1** = C 기능 유지).
0 이면 `LASER_CTRL[8] RUNTIME_LIMIT_EN` 을 0 으로 묶어 비교 트리가 통째로 최적화된다.
**정적 parameter 한계(PAN/TILT 32~224)는 그대로 강제되므로 안전 한계 자체는 안 없어진다.**
PS 에서 런타임으로 좁히는 기능만 빠진다.

A 가 wrapper 에서 같이 한 두 가지 (C 파일 무수정):

```text
1. servo_pos_stat / control_stat 를 1 cycle 등록해서 낸다
   -> 등록 전 OOC WNS -1.904 ns (control_stat[4] 가 critical path 였다)
      등록 후 -0.097 ns. 상태값이라 1 cycle 늦어도 의미가 안 변한다
2. PAN/TILT/SAFE_LIMIT/LASER_CTRL/LASER_CAL 을 1 cycle 등록해서 C 에 준다
   -> PS 가 사람 시간 단위로 쓰는 설정값. 배치 자유도를 준다
      (EVENT_CFG 는 안 끊는다. src_valid 와 같은 cycle 정합이 필요하다)
```

## 12.7 산출물 지문

> ⚠ **아래 md5 는 폐기다.** 그 뒤로 RTL 이 여러 번 바뀌어 전량 재생성했다.
> **현재값은 §15.5 다.** 이 표로 파일을 검증하면 "손상됐다" 로 오판한다.

| 파일 | 크기 | md5 | 보드 사용 |
|---|---:|---|---|
| `results/npu_soc.bit` (A 단독) | 4,045,674 | `e0e008cabb2f5eaf61baca85ed520f8b` | 가능 (무변경) |
| `results/npu_soc.xsa` | 427,732 | `364757e1dbb349ca55f29d3c6c0f365a` | 〃 |
| `results/npu_test.elf` | 217,672 | `4854670d5bea9d1aa4d0de0d8e67d35a` | 〃 |
| `results/npu_soc_cfull.bit` | 4,045,674 | `d010eb3af312d559dd2ccd8acbe2ad6f` | **금지 — 타이밍 VIOLATED** ⚠ **폐기. 이 md5 파일은 이제 디스크에 없다. §13.6 참조** |
| `results/npu_soc_cfull.xsa` | 458,340 | `30e6d2b5b4685bb0c51798ca23256de3` | 〃 |
| `results/npu_soc_cfull_nortlim.bit` | 4,045,674 | `4014f3631354fecb14b8973cd87908d0` | **가능 (MET, WNS +0.835)** |
| `results/npu_soc_cfull_nortlim.xsa` | 452,070 | `47c0ac7f9d7801f876503b6cc8a47e84` | 〃 |

`npu_soc_cfull.bit` / `.xsa` 는 `.gitignore` 로 추적 제외했다. 구우면 안 되는 물건이다.
측정 근거인 `.rpt` 는 추적한다.

`npu_test.elf` 는 다시 안 만들었다. 레지스터 맵과 PS7 설정이 A 단독 빌드와 동일해서
`npu_soc_cfull_nortlim.bit` 위에서 그대로 돈다. **단 보드 실증은 [대기] 다.**

## 12.8 BD 빌드에서 최적화로 사라지는 것 (수치 해석 주의)

`-cfull` BD 는 실제 Event Source 하드웨어가 없어 `src_*` 를 xlconstant 0 으로 묶는다.
그래서 **`event_adapter` 의 Binning 역수 곱셈기가 통째로 최적화된다.**
C 전체 논리를 포함한 수치는 OOC(`results/top_system_c_impl_util.rpt`) 쪽을 봐야 한다.

`servo_pos_stat` / `control_stat` 도 BD 에서는 소비처가 없어 사라진다
(0x58/0x5C RO Register 는 `CHANGE_REQUEST_A_003` **[대기]**).

`laser_arm_hw` 는 **상수 0 으로 안 묶었다.** 상수로 묶으면 `laser_interlock` 자격 판정이
통째로 최적화돼 수치가 실제보다 낮게 나온다 (§35 위반). SW1(P15) 에 연결했고,
**보드 시험 절차에서 SW1 을 DOWN(0) 으로 유지한다.**

## 12.9 아직 안 끝난 것

| 항목 | 상태 | 막고 있는 것 |
|---|---|---|
| 100 MHz 전 기능 MET | **[C 대기]** | `A_TO_C_V01_REQUEST_001.md` 요청 1 |
| C 실물 보드 동작 (서보 4채널) | **[대기]** | 서보 하드웨어 + 외부 5 V 전원 |
| 실제 Event Source 연결 | **[C 대기]** | 요청 3. 지금은 `src_*` 가 0 |
| `0x58` / `0x5C` RO Register | **[C 대기]** | `CHANGE_REQUEST_A_003` 변경 1 |
| Direct START | **[C 대기]** | 〃 변경 2. 현재 PS-managed 로 동작 |
| Event Window 33.333 ms 확정 | **[B/C 대기]** | 〃 변경 3 |
| `laser_en` 실제 광원 | **[C 대기]** | 안전조건 승인 전까지 `laser_arm_hw=0` |

---

# 13. C `c_control_v09` 반영 — 100 MHz 전 기능 MET (2026-08-27)

> 이 절은 §12.6 에서 발견한 **유일한 차단 항목**이 해소된 기록이다.
> §12 의 수치는 `c_control_v08` 기준이고 폐기되지 않는다 — 비교용으로 남긴다.
> 이 절의 수치가 현재값이다.

## 13.1 무엇을 받았나

C 저장소 `https://github.com/kimdk1005-collab/NPU_Project`
`main` = **`0daa431130274f19a369d27d3eddf59fe5cbc257`**
(실제 수정 커밋 `7ab88ce63d0ccee5a731a47d933a1f2d0bb536f7`, PR #18)

C 버전: `C_EVENT=c_event_v04`, `C_CONTROL=c_control_v09`, `INTERFACE=ifc_v0.5`

`fa85a25`(§12 에서 통합한 것) → `0daa431` 사이에서 **A 가 이식한 RTL 중 바뀐 것은 1 개뿐이다.**

```bash
$ git diff --stat fa85a25 0daa431 -- rtl/
 rtl/control/component_manual_test_top.v      | 301 +++    # C 단독 부품시험. A 미이식
 rtl/control/dual_head_control.v              |  69 +-     # <- 이것만 이식 대상
```

나머지 C RTL 7 종은 **md5 가 완전히 동일**하다. 재검증으로 확인했다.

| 파일 | md5 | 상태 |
|---|---|---|
| `rtl/event/event_adapter.v` | `38c263266df76b61b7f3ccbb102d59a6` | 무변경 |
| `rtl/event/event_accumulator.v` | `6a3488b09b35d77e9acc4dfd037a5219` | 무변경 |
| `rtl/control/c_event_control_top.v` | `3553d07003ea44c711128e3302b7c14e` | 무변경 |
| `rtl/control/laser_head_controller.v` | `ec5fcf5e5dd8c241a6c4c3a9353e9295` | 무변경 |
| `rtl/control/laser_interlock.v` | `2b532426c6a17a30e740e8597c71c44a` | 무변경 |
| `rtl/control/servo_pwm.v` | `66849483d578ce9fa583a00566570eee` | 무변경 |
| `rtl/control/tracking_controller.v` | `1274f1f728079867b864701de91377d3` | 무변경 |
| `rtl/control/dual_head_control.v` | `2d9ecdff7c5ca59e9b298f1cfc99e6d5` → **`313275d5db28c6418d5f7baf1739f39c`** | **교체** |

### 이식 파일 목록 (선별 이식. C 저장소 전체를 덮어쓰지 않았다)

| 파일 | 처리 | 새 md5 |
|---|---|---|
| `rtl/control/dual_head_control.v` | 교체 | `313275d5db28c6418d5f7baf1739f39c` |
| `tb/control/tb_dual_head_control.v` | 교체 | `c6a07d9db155aa80d998f2c0c7d654d2` |
| `handoff/C_EVENT_CONTROL_HANDOFF.md` | v08 → **v09** 교체 | `14038b805e99fee132a09cc451830c20` |
| `docs/from_c/C_TO_A_REPLY_005.md` | 신규 수신본 | `9faec2096e84b9474b576769cd3853a3` |
| `docs/from_c/C_TO_A_APPROVAL_D3_A002_rev2.md` | 신규 수신본 | `2852bb3cfc6ae8db2748e8696aa7dc5b` |

**안 가져온 것** — `rtl/control/component_manual_test_top.v`,
`tb/control/tb_component_manual_test_top.v`, `constraints/c_component_manual_test.xdc`,
`sim/create_component_manual_test_project.tcl`, `sim/run_c_event_control_ooc.tcl`,
`docs/C_COMPONENT_MANUAL_TEST.md`. 전부 **C 단독 부품 시험용**이라
A 통합 top 과 핀이 겹치고 A 경로에서 쓰이지 않는다. §12.1 과 같은 기준이다.

기존 `docs/from_c/` 8 종은 상류와 **전부 동일**해서 갱신하지 않았다 (`cmp` 확인).

## 13.2 C 가 무엇을 고쳤나

`rtl/control/dual_head_control.v` — `A_TO_C_V01_REQUEST_001.md` **요청 1 그대로**.

바뀐 구조:

```text
[before  c_control_v08]  조합 1 cycle, 논리 14 단
  AXI SAFE_LIMIT/SAFE_LIMIT2
    -> runtime_limit_values_ok  (8쌍 x 2 = 16 항 비교)
    -> pan1_min_eff .. tilt2_max_eff  (8 개 mux, wire)
    -> clamp_u8 -> laser_interlock 자격판정 -> confirm_count / on_count

[after   c_control_v09]  Register 로 절단
  AXI SAFE_LIMIT/SAFE_LIMIT2
    -> runtime_limit_values_ok_c (16 항 비교)
    -> [FF] pan1_min_eff .. tilt2_max_eff  (8 개 x 8 bit = 64 FF, reg)
  ---- 여기서 경로가 끊긴다 ----
    -> clamp_u8 -> laser_interlock 자격판정 -> confirm_count / on_count
```

**A 가 제안한 것보다 안전하다.** A 는 판정 비트 1 개만 등록하자고 제안했는데,
C 는 **검증된 제한값 8 개를 통째로 원자 등록**했다. 판정 비트만 등록하면
AXI write 전이 중에 "이전 판정 + 새 raw 값" 조합이 한 cycle 새어 나갈 수 있다.
C 회신 `docs/from_c/C_TO_A_REPLY_005.md` §1 에 그 이유가 적혀 있다.

동작 계약 (C 회신 §1):

```text
reset                       -> 정적 parameter 한계, ACTIVE=0, FAULT=0
enable + 8 개 값 모두 valid  -> 다음 clock 에 8 개를 원자 적용, ACTIVE=1
enable + 하나라도 invalid   -> 정적 parameter 한계, ACTIVE=0, FAULT=1
disable                     -> 정적 parameter 한계, ACTIVE=0, FAULT=0
```

reset 기본값이 정적 한계라 **fail-safe 방향**이다.
`runtime_limits_active` / `runtime_limit_fault` 가 1 cycle 늦어졌지만 둘 다
`CONTROL_STAT` 진단 비트라 PS 가 AXI 로 읽는 시점에서 의미가 안 변한다.

## 13.3 A 가 같이 고친 것 — SW1/SW3 2FF 동기화

`rtl/integration/top_system_c.v` (A 소유).

**문제.** `laser_arm_hw`(SW1/P15) 와 `emergency_stop_hw`(SW3/T16) 은 Zybo
슬라이드 스위치다. `s_axi_aclk` 와 위상 관계가 없고 기계 접점이라 전이 중
중간 전압이 그대로 들어온다. §12 까지는 이 둘을 **동기화 없이** C 의
`laser_interlock` 자격 판정에 직결하고 있었다. metastability 가 안전 블록 안으로
퍼지는 구조다.

**고친 것.** wrapper 안에서 2 단 FF 로 받는다. reset 기본값은 fail-closed:

```verilog
    reg [1:0] arm_sync, estop_sync;
    always @(posedge s_axi_aclk) begin
        if (!s_axi_aresetn) begin
            arm_sync   <= 2'b00;   // 무장 해제
            estop_sync <= 2'b11;   // 정지
        end else begin
            arm_sync   <= {arm_sync[0],   laser_arm_hw};
            estop_sync <= {estop_sync[0], emergency_stop_hw};
        end
    end
```

E-stop 을 reset 에 1 로 두면 C 의 `arm_seen_low` 재무장 래치가 전원인가 직후
반드시 한 번 LOW 를 보므로, **스위치를 올린 채 전원을 넣어도 자동 점등되지 않는다.**
이건 C 가 이미 요구하던 절차(전원인가 후 수동 재무장)와 같아서 새 부담이 아니다.

**C 파일은 안 건드렸다** (§5.4). A 소유 wrapper 안에서만 처리했다.

## 13.4 RTL 회귀 — **16 TB × 3 case = 48/48 PASS**

C 수정 이식 직후 1 회, 2FF 추가 후 1 회, 총 2 회 전량 재현했다. 둘 다 동일.

```bash
for c in case00 case01 case02; do TV_DIR=../test_vectors/$c/ ./sim/run_sim.sh; done
```

| case | exit | TB | `[FAIL]`/`FAILED` |
|---|---:|---:|---:|
| case00 | 0 | 16 | 0 |
| case01 | 0 | 16 | 0 |
| case02 | 0 | 16 | 0 |

### 판정 수 — `tb_dual_head_control` 이 33 → **43** 으로 늘었다

C 가 원자 등록 전이 조건 10 개를 TB 에 추가했다 (T8 6 개 + T9 4 개).

| TB | 소유 | case00 판정 수 |
|---|---|---:|
| `tb_event_adapter` | C | 23 |
| `tb_event_accumulator` | C | 14 |
| `tb_event_pipeline` | C | 15 |
| `tb_servo_pwm` | C | 6 |
| `tb_tracking_controller` | C | 30 |
| `tb_laser_head_controller` | C | 27 |
| `tb_laser_interlock` | C | 38 |
| `tb_dual_head_control` | C | **43** (v08 시절 33) |
| `tb_c_event_control_top` | C | 27 |
| **C 이식본 9 종 합계** | | **223** (v08 시절 213) |
| `tb_npu_requant` | A | 3150 case |
| `tb_npu_pe` | A | 300 MAC |
| `tb_npu_conv_dense` | A | 8192 byte |
| `tb_npu_full` | A | Golden 완전일치 |
| `tb_npu_axi` | A | 84 |
| `tb_top_system` | A | 17 |
| `tb_top_system_c` | A | 25 |

> **223 과 341 을 섞지 마라.** 223 은 **A 저장소가 이식한 9 종** 합계다.
> C 회신 §7 이 말하는 341 은 **C 저장소 전량 13 종** 이고, A 가 안 가져온
> `tb_board_io` / `tb_dual_head_board_io` / `tb_ky008_laser_board_io` 와
> C 단독 부품시험 TB 를 포함한다. 포함 범위가 다르다. §12.4 와 같은 주의다.

`tb_top_system` 17 check 가 그대로 통과한다 = **A 단독 경로가 안 깨졌다.**

## 13.5 배치배선 실측 — **차단 해소**

### OOC `top_system_c` (C 논리 전량 포함, 기본 전략)

```bash
cd build && vivado -mode batch -source ../sim/run_impl_cfull.tcl
```

| | c_control_v08 | **c_control_v09 + 2FF** |
|---|---:|---:|
| LUT | 1871 | **1945** |
| FF | 1620 | **1690** |
| BRAM | 12 | 12 |
| DSP | 18 | 18 |
| WNS | **-0.248 VIOLATED** | **+0.531 MET** |
| WHS | +0.052 | **+0.120** |
| Fmax | — | **105.6 MHz** |

근거: `results/top_system_c_impl_util.rpt` · `results/top_system_c_impl_timing.rpt`

FF 가 +70 늘었다. 내역이 정확히 맞는다 — C 의 `*_eff` 8 개 × 8 bit = **64**,
`runtime_limits_active_q`/`runtime_limit_fault_q` = **2**, A 의 2FF 동기화 = **4**.

**최악 경로가 바뀌었다.** 이제 `dual_head_control` 이 크리티컬 패스에 없다.

```text
Slack (MET) :             0.531ns
  Source:                 s_axi_aresetn (input port)
  Destination:            u_a/u_axi/r_scratch_reg[24]/R
  Data Path Delay:        7.834ns  (logic 0.124ns (1.583%)  route 7.710ns (98.417%))
  Logic Levels:           1  (LUT1=1)
  Input Delay:            2.000ns
```

논리 1 단에 배선 98%. 이건 **OOC 인공 input delay 2.000 ns + reset fanout** 이지
실제 논리 경로가 아니다. §12.6 에서 봤던 논리 14 단 / data path 10.195 ns 짜리
`q_safe_limit2_reg[22] -> on_count_reg[4]` 경로는 사라졌다.

### 실제 Block Design + Bitstream

```bash
cd build && vivado -mode batch -source ../sim/run_bd.tcl -tclargs -cfull
cd build && vivado -mode batch -source ../sim/run_bd.tcl -tclargs -cfull -nortlim
```

| | A 단독 | **+ C 전 기능** | + C `-nortlim` |
|---|---:|---:|---:|
| LUT | 1441 (2.71%) | **2280 (4.29%)** | 2137 (4.02%) |
| FF | 1392 (1.31%) | **2134 (2.01%)** | 2005 (1.88%) |
| BRAM | 8 (5.71%) | **12 (8.57%)** | 12 (8.57%) |
| DSP | 12 (5.45%) | **18 (8.18%)** | 18 (8.18%) |
| WNS | +0.842 | **+0.548 MET** | +0.617 MET |
| WHS | +0.066 | **+0.042** | +0.032 |

근거: `results/bd_util.rpt` · `bd_timing.rpt` · `bd_util_cfull.rpt` ·
`bd_timing_cfull.rpt` · `bd_util_cfull_nortlim.rpt` · `bd_timing_cfull_nortlim.rpt`

**`-nortlim` 우회는 이제 필요 없다.** 전 기능 빌드가 WNS +0.548 ns 로 닫힌다.
`-nortlim` 은 기능 격리 디버그 스위치로만 남긴다. 산출물이 구 RTL 기준으로
디스크에 남아 있으면 잘못 구울 위험이 있어 **새 RTL 로 같이 재생성**했다.

> **왜 `-nortlim` 이 전 기능보다 WNS 가 겨우 0.069 ns 높은가.**
> v08 시절엔 그 차이가 0.992 ns (-0.157 vs +0.835) 였다. cone 이 사라졌으니
> 이제 두 빌드의 최악 경로가 사실상 같아졌다는 뜻이고, 예상되는 결과다.

### `results/` 안에 v08 시절 리포트가 섞여 있다 — 어느 게 현재값인지

| 파일 | 기준 | 현재값인가 |
|---|---|:---:|
| `top_system_c_impl_util.rpt` / `_timing.rpt` / `_critpath.rpt` | **v09** | **O** |
| `bd_util_cfull.rpt` / `bd_timing_cfull.rpt` | **v09** | **O** |
| `bd_util_cfull_nortlim.rpt` / `bd_timing_cfull_nortlim.rpt` | **v09** | **O** |
| `top_system_c_explore_*.rpt` | v08 | **X** — §12.6 전용 이력 |
| `top_system_c_impl_nortlim_*.rpt` | v08 | **X** — 〃 |

뒤의 두 묶음은 **지우지 않았다.** §12.6 이 인용하는 근거 파일이라 지우면
그 절의 주장이 근거를 잃는다. 대신 재생성도 안 했다 — OOC 리포트는 읽는 용도라
잘못 구울 위험이 없기 때문이다. 반면 `_nortlim` **비트스트림**은 구울 수 있으므로
새 RTL 로 재생성했다.

### `-explore` 는 이제 안 쓴다

v08 시절엔 `-explore` place/route 지시자로 겨우 WNS +0.035 ns (여유 0.35%) 를
만들어 낸 적이 있다. 기본 전략이 여유 있게 닫히므로 **더 이상 필요 없다.**
`sim/run_impl_cfull.tcl` 의 `-explore` 옵션은 스크립트에 남겨 두지만
정상 경로가 아니다. 그 시절 수치는 §12.6 에 있고 `c_control_v08` 기준이다.

## 13.6 산출물 지문

> ⚠ **아래 md5 는 전부 폐기다 (2026-08-27 시점 기록).**
> 2026-08-28 CR A-003 구현으로 RTL 이 바뀌어 전량 재생성했다.
> **현재값은 §15.5 다.** 이 표의 값으로 파일을 검증하면 "손상됐다" 로 오판한다.

| 파일 | md5 | 판정 | 보드 |
|---|---|---|---|
| `results/npu_soc.bit` | `e0e008cabb2f5eaf61baca85ed520f8b` | MET | A 단독 시험용 |
| `results/npu_soc.xsa` | `364757e1dbb349ca55f29d3c6c0f365a` | — | 〃 |
| `results/npu_test.elf` | `4854670d5bea9d1aa4d0de0d8e67d35a` | — | 공용 |
| **`results/npu_soc_cfull.bit`** | **`0c65413fa243943cd65bbe7b33aeaf4f`** | **MET** | **정식 보드용** |
| **`results/npu_soc_cfull.xsa`** | **`961613ed3b1baab2a896f364a3e32380`** | — | 〃 |
| `results/npu_soc_cfull_nortlim.bit` | `78607338ab918a736411e1a2c9b2ddba` | MET | 디버그 전용 |
| `results/npu_soc_cfull_nortlim.xsa` | `0ef02474e4a69aacd5dd7613aee64373` | — | 〃 |

**A 단독 산출물 3 종의 md5 가 안 바뀌었다.** `top_system.v` 를 안 건드렸다는 증거다.

`.gitignore` §10 의 `npu_soc_cfull.bit`/`.xsa` 추적 제외를 **해제했다.**
VIOLATED 라서 넣었던 것인데 이제 MET 이고 보드용 정식 산출물이다.

## 13.7 C 가 승인한 것 (`docs/from_c/C_TO_A_REPLY_005.md`)

| 항목 | 이전 | C 회신 | 조건 |
|---|---|---|---|
| `D3_FREEZE_REQUEST_A_002` rev.2 §2.13 좌표변환 | [대기] | **승인** | 별도 승인서 `C_TO_A_APPROVAL_D3_A002_rev2.md`. `k_x/k_y` 크기·부호는 실물 측정 후 확정 |
| CR A-003 변경 1 — `0x58`/`0x5C` RO | [대기] | **승인** | 현재 C wrapper 의 32-bit 포트/bit 배치 그대로 |
| CR A-003 변경 2 — Direct START | [대기] | **승인** | `npu_start = INPUT_SRC ? tensor_start : axi_start_pulse`. 두 START 동시 활성 금지 |
| CR A-003 변경 3 — Window 33.333 ms | [대기] | **승인** | `WINDOW_US=33333`, `WINDOW_SRC=1`, 640×480 YUYV 30 FPS |
| 실제 Event Source | [대기] | **확정** | PS 640×480 YUYV Webcam Frame Difference. **PS→PL bridge 는 A 소유·미구현** |
| 핀 배치 7 종 | [대기] | **승인** | A 의 `constraints/zybo_z7_20_cfull.xdc` 와 완전 일치 |
| `laser_interlock` 기본값 유지 | 통지 | **유지 확약** | `LOCK_CONFIRM_UPDATES=3` 등 안 낮춘다 |

### `src_pol` 극성 표기가 뒤집혔다 — 확인할 것

C 가 handoff v09 에서 고쳤다.

```diff
- | `src_pol` | In | 1 | 1 = Positive, 0 = Negative |
+ | `src_pol` | In | 1 | 0 = Positive, 1 = Negative |
```

**A RTL/TB 에는 영향이 없다.** 이유:
- `rtl/control/c_event_control_top.v:141` 이 `event_pol = src_pol ^ event_cfg[1]` 이다.
  극성 반전이 `EVENT_CFG[1]` 런타임 비트로 이미 열려 있다.
- Tensor Channel 0 = Positive / Channel 1 = Negative 이고
  `event_accumulator` 주소가 `(pol<<12)|(y<<6)|x` 라 `src_pol=0` → Channel 0 이다.
  즉 **`0=Positive` 쪽이 A/B 의 CHW 규약과 맞는 방향**이다.
- `tb_top_system_c` 는 golden tensor → 이벤트 → tensor 왕복 시험이라
  `src_pol <= i[12]` (채널 인덱스) 로 자체 정합이고 극성 정의와 무관하게 통과한다.

**실제 PS→PL bridge 를 만들 때 여기서 틀리면 두 채널이 통째로 바뀐다.**
bridge 구현 시 `EVENT_CFG[1]=0` 기준으로 `0=Positive` 를 넣어야 한다.

## 13.8 아직 안 끝난 것

| 항목 | 상태 | 막고 있는 것 |
|---|---|---|
| ~~100 MHz 전 기능 MET~~ | **[완료] §13.5** | — |
| ~~§2.13 좌표변환 승인~~ | **[완료] C 승인** | — |
| ~~CR A-003 승인~~ | **[완료] 3 건 전부 승인** | — |
| ~~실제 Event Source 규격~~ | **[완료] 확정** | — |
| `0x58`/`0x5C` RO Register 구현 | **[A 미착수]** | 승인 났다. A 가 `npu_axi.v` 에 넣으면 된다 |
| Direct START 구현 | **[A 미착수]** | 〃. 현재 PS-managed 로 정상 동작 중 |
| PS→PL Event Bridge | **[A 미구현]** | 이게 없어서 `WINDOW_SRC` 기본값이 아직 0 이다 |
| `C_TO_A_REPLY_005.md` 커밋 해시 | **[C 대기]** | §1/§7 이 placeholder. `A_TO_C_V02_REQUEST_001.md` |
| Servo 축 방향·실물 범위 | **[C 대기]** | 실물 측정 |
| FOV·baseline·Offset | **[C 대기]** | 2 m 중앙+네 모서리 실측 |
| 실제 광원 자동 경로 | **[금지]** | C 가 미승인. LED/dummy-load 까지만 |
| C 실물 보드 동작 (서보 4채널) | **[대기]** | 서보 하드웨어 + 외부 5~6 V / 6~8 A |
| 보드 재시험 (v03 골든) | **[A 대기]** | `npu_soc_cfull.bit` 로 STEP 1~6 |

---

# 14. B V04 연속 프레임 검수와 `model_v04` 재학습 판정 (2026-08-28)

## 14.1 수신물

```text
b_to_a_temporal_sequences_v03_001/
  no-target 3 sequence × 90 = 270 NPZ
  target    3 sequence × 90 = 270 NPZ
  Manifest 3 / session·sequence metadata / B 문서 2
```

원본은 B 비공개 조건이므로 `.gitignore`로 추적만 제외하고 삭제하지 않았다.
`B_TO_A_FREEZE_APPROVAL_001.md`와 `B_TO_A_V04_RESPONSE_001.md`는 수신본을 루트에
바이트 그대로 복사했다. B 서명 문서를 A가 임의 수정하지 않았다.

## 14.2 무결성·계약 검증

| 항목 | 결과 |
|---|---:|
| NPZ SHA-256 / 크기 | **540/540 일치** |
| shape / dtype | **540/540 `(64,64,2)` / `int8`** |
| 무표적 / 표적 | 270 / 270 |
| 연속성 | 6시퀀스 모두 frame index `1..90`, 누락 0 |
| Session/summary metadata | **12/12 일치** |
| B 문서 | **2/2 일치** |
| 표적 좌표/Heatmap mapping | **270/270 일치** |
| 촬영 간격 | 시퀀스별 median 32~33 ms, 역전 0 |

ZIP 본체는 수신 폴더에 없어서 선언된 ZIP 해시는 재계산하지 못했다. 대신 실제 압축
해제 구성원을 Manifest의 개별 SHA-256으로 전수 대조했다. 통합 content SHA-256은
`ff7d28e5c6120b637794db30a98f47f935a338e00f2d3d3d2e030c952fd68d2f`다.

## 14.3 A INT8 독립 추론

`sw/cpu_baseline.c`를 shared library로 빌드해 HWC NPZ를 NPU CHW 계약으로 변환한 뒤
540개를 전수 실행했다. 이 경로는 case00/01/02에서 21 check bit-exact를 통과했다.

| 항목 | `model_v03` A 실측 |
|---|---:|
| 무표적 `score>0` | **246/270** |
| 표적 `score>0` | 270/270 |
| 표적 정답 Cell 완전 일치 | **22/270** |
| 표적 위치오차 median / mean / max | **16.0 / 15.847 / 40.0 px** |
| 표적 score > 무표적 score AUC | **0.724465** |
| 무표적 score min/median/max | 0 / 31.0 / 127 |
| 표적 score min/median/max | 2 / 63.5 / 127 |

## 14.4 시간축 Gate 탐색

`score>SCORE_TH`, 이전 좌표와 Chebyshev 거리 `<=R`, 연속 `N` 조건으로
`SCORE_TH 0..127`, `N 2..20`, `R={0,8,16,24,32}`를 탐색했다.

- 실용 범위 `N<=10`: 무표적 3개를 모두 막고 표적 3개를 모두 살리는 조합 **0개**
- 완전 차단 후보: `SCORE_TH=34`, `N=20`, `R>=16`
- 이 후보의 표적 최초 통과: 22 / 76 / 79 frame — 두 시퀀스 약 2.5~2.6초

따라서 PS Gate는 보조 안전장치로 유지하되 `model_v03` 문제의 주 해결책으로 삼지 않는다.

## 14.5 판정

```text
[PASS] B V04 전달물 무결성·형식·연속성
[PASS] 승인서 정정본 / Event Window 회신 수신
[FAIL] model_v03의 V04 무표적 억제 및 새 표적 위치 일반화
[필요] 별도 Train/Validation 세션으로 model_v04 재학습
```

V04 540개는 `training_allowed=false` 외부 Test다. B는 이를 학습·Calibration·후보
선택에 쓰지 않고 후보 확정 후 마지막 외부 평가에만 쓴다. 재학습 방법, 합격 수치,
전달물 목록은 `A_TO_B_V05_RETRAIN_REQUEST_001.md`가 정본이다.

## 14.6 최종 통합 준비도

| 구분 | 판정 | 남은 것 |
|---|---|---|
| **최종 통합 구현 착수** | **가능** | B/C 인터페이스·C RTL·100 MHz 타이밍·V04 평가 근거 준비됨 |
| **현재 v03로 A 작업 병행** | **가능** | `0x58`/`0x5C`, Direct START, PS→PL Bridge, 연속 Firmware/Telemetry |
| **최종 모델 동결** | **불가** | B `model_v04` 재학습·A bit-exact 재통합 필요 |
| **Closed-loop 보드 검증** | **불가** | 위 구현 + C V02 실측 + 주변장치 필요 |
| **최종 시연/레이저 자동 경로** | **불가** | C 안전조건·실물 교정·전체 Gate 검증 전 금지 |

모니터링 앱은 최종 통합·보드 검증 뒤 만든다. 지금은
`docs/MONITORING_APP_IMPLEMENTATION_GUIDE.md`만 확정한다.

---

# 15. CR A-003 구현 — `0x58`/`0x5C` RO + Direct START (2026-08-28)

`docs/CHANGE_REQUEST_A_003_c_integration.md` 변경 1·2 는 2026-08-27 에
C 승인이 났지만 A 가 구현하지 않은 채로 있었다. 그것을 구현하고 재검증한 기록이다.

**§22 순서를 지켰다.** CR 먼저(2026-08-27 승인) → 코드 나중(2026-08-28).
승인이 안 난 PS→PL Event Bridge 는 **구현하지 않고** 새 CR 로 올렸다
(`docs/CHANGE_REQUEST_A_004_ps_pl_event_bridge.md` **[대기]**).

## 15.1 무엇을 넣었나

| 변경 | 넣은 것 | reset 값 |
|---|---|---|
| 1 | `0x58 SERVO_POS_STAT` (RO) / `0x5C CONTROL_STAT` (RO) | 입력 그대로 |
| 2 | `CTRL[5] HW_START_EN` + `npu_axi.hw_start` | **0** = 예전과 동일 |
| — | `VERSION` `0x4E50_0100` → **`0x4E50_0101`** | — |

파일 목록과 설계 근거는 CR A-003 §6 에 있다. 여기서는 **측정값**만 남긴다.

**C 소유 파일은 한 글자도 안 고쳤다** (`rtl/event/`, `rtl/control/`, §5.4).
C 가 이미 내주고 있던 `servo_pos_stat` / `control_stat` / `tensor_start` 를
A 소유 wrapper(`top_system_c.v`)에서 받아 `top_system` 으로 넘겼을 뿐이다.

## 15.2 RTL 회귀 — **16 TB × 3 벡터 케이스 = 48/48 PASS**

`./sim/run_sim.sh` (case00 / case01 / case02), 전부 exit 0, FAIL 0.

| TB | 이전 | **이후** | 늘어난 검사 |
|---|---:|---:|---|
| `tb_npu_requant` | 3150 | 3150 | — |
| `tb_npu_pe` | 300 | 300 | — |
| `tb_npu_conv_dense` | — | — | Conv1 8192 B 일치 |
| `tb_npu_full` | — | — | Golden Model 완전 일치 |
| `tb_npu_axi` | 84 | **120** | §18 RO 2 종 6 · §19 Direct START 28 (19a~19j) |
| `tb_top_system` | 17 | **27** | 0x58/0x5C 통과 2 · CASE 3 Direct START 8 |
| C 이식본 9 종 | **223** | **223** | 변경 없음 (C 파일 무수정) |
| `tb_top_system_c` | 25 | **37** | FRAME 3 Direct START 9 · AXI↔포트 일치 3 |

C 이식본 9 종 내역 (2026-08-28 재측정, 변동 없음):
`tb_event_adapter` 23 / `tb_event_accumulator` 14 / `tb_event_pipeline` 15 /
`tb_servo_pwm` 6 / `tb_tracking_controller` 30 / `tb_laser_head_controller` 27 /
`tb_laser_interlock` 38 / `tb_dual_head_control` 43 / `tb_c_event_control_top` 27 = **223**

> C 저장소 전량 13 종 **341 check** 는 **포함 범위가 다르다.** 223 과 섞지 마라.

### 15.2.1 `tb_npu_axi` §19 가 실제로 증명한 것

Direct START 를 "동작한다" 로 끝내지 않고 **경계 10 가지**를 전부 봤다.
19h/19i/19j 는 2026-08-28 보강분이다 (§15.2.1.1).

| # | 상황 | 기대 | 결과 |
|---|---|---|---|
| 19a | 무장 전 `hw_start` pulse | 무시. ERROR 도 안 선다 | PASS |
| 19b | `HW_START_EN=1` / `INPUT_SRC=0` | 여전히 무시 (둘 다 봐야 무장) | PASS |
| 19c | 무장 후 pulse | START 1 회 + DONE sticky clear | PASS |
| 19d | 무장 중 PS 가 `CTRL.START` | **pulse 없음 + ERROR** | PASS |
| 19e | `BUSY` 중 `hw_start` | 유실. ERROR 로 남긴다 | PASS |
| 19f | `START\|INPUT_SRC` 로 무장 해제와 동시 START | 정상 수락 | PASS |
| 19g | 해제 뒤 pulse | 다시 무시 | PASS |
| **19h** | **무장 해제+START write 와 `hw_start` 가 같은 cycle** | **PS 가 이기고 HW pulse 는 ERROR** | PASS |
| **19i** | **무장 유지+START write 와 `hw_start` 가 같은 cycle** | **HW 가 이기고 PS 는 ERROR** | PASS |
| **19j** | 전 구간 | `start_pulse`/`hw_start_pulse` 가 같은 cycle 에 뜬 적 0 | PASS |

19d/19f 가 C 지시 *"두 START 를 동시에 활성화하지 마라"* 를 RTL 이 강제한다는 증거다.

### 15.2.1.1 같은 cycle 충돌 — 처음에 빠져 있던 경계 (2026-08-28 보강)

**초판에는 인수인계 cycle 의 동시성 구멍이 있었다.** 무장 상태에서 PS 가
`CTRL = 0x09` (무장 해제 + START) 를 쓰는 **바로 그 cycle** 에 C 의
`tensor_start` 가 오면 두 경로가 동시에 성립했다.

```text
PS 쪽 : w_arm_after = wdata[5]&wdata[3] = 0  -> START 수락, start_pulse <= 1
HW 쪽 : hw_start_armed 는 아직 등록된 옛 값 1 -> hw_start_pulse <= 1
```

`npu_start` 가 OR 라 core 에는 pulse 가 한 번만 가서 **이중 추론은 없었다.**
하지만 두 가지가 문제였다.

1. "두 START 가 RTL 에서 배타적" 이라는 설명이 레지스터 수준에서 **거짓**이 된다
2. **HW 프레임 시작 1 건이 아무 흔적 없이 사라진다** — 이 프로젝트가 다른
   유실(BUSY 중 / SOFT_RESET 중)은 전부 `ERROR` 로 남기는 것과 앞뒤가 안 맞는다

`ps_start_accept` 를 추가해 배타성을 실제로 강제했다.

```verilog
// W_WRITE 의 A_CTRL 분기와 조건이 완전히 같아야 한다
wire ps_start_accept = (wst == W_WRITE) & (waddr_idx == A_CTRL)
                     & wstrb_q[0] & wdata_q[0]
                     & ~npu_busy & ~w_arm_after;

if (hw_start_req) begin
    if (npu_busy | (soft_rst_cnt != 4'd0) | ps_start_accept) err_sticky <= 1'b1;
    else begin hw_start_pulse <= 1'b1; done_sticky <= 1'b0; end
end
```

**우선권을 PS 에 준 이유.** 그 cycle 의 write 가 곧 *"이제부터 내가 START 를
소유한다"* 는 명시적 선언이다. 반대로 무장을 유지한 채(`0x29`) START 를 쓰면
소유권을 안 넘긴 것이므로 PS 쪽이 거부되고 HW 가 이긴다 (19i).
어느 쪽이든 **진 쪽은 `STATUS.ERROR` 로 남는다.** 조용히 사라지지 않는다.

**시험이 헛돌지 않는다는 것도 같이 증명했다.**

| 어떻게 | 무엇으로 |
|---|---|
| 충돌을 실제로 만들었나 | `collide_cnt` — DUT 내부 `hw_start_req` 와 `wst==W_WRITE` 인 CTRL START write 가 겹친 횟수. 19h/19i 각 **1** 이어야 통과 |
| 배타성이 지켜졌나 | `both_cnt` — `start_pulse & hw_start_pulse` 가 동시에 1 인 cycle 수. 전 구간 **0** |
| 누가 이겼나 | `ps_pulse_cnt` / `hw_pulse_cnt` 를 따로 셈 |

`npu_start` 는 OR 라 **밖에서 보면 어떤 경우에도 pulse 1 개다.**
그래서 외부 신호만 봐서는 배타성을 증명할 수 없다. DUT 내부 pulse 를 직접 세야 한다.

> **이 시험이 진짜인지도 확인했다.** `ps_start_accept` 한 항만 빼고 다시 돌리면
> `tb_npu_axi` 가 **3 / 120 불일치**로 떨어진다 (19h 의 HW pulse, 19h 의 승자,
> 19j 의 배타성). 넣으면 120/120 이다. 시험이 이 수정 때문에 통과하는 게 맞다.

`npu_start = start_pulse | hw_start_pulse` 는 **그대로 OR 로 둔다.** 배타성이
보장된 뒤에도 OR 인 이유는, 혹시 배타성이 깨지더라도 core 에는 pulse 가 한 번만
가서 이중 추론이 안 나는 fail-safe 가 되기 때문이다.

### 15.2.2 `tb_top_system_c` FRAME 3 — PS 가 START 를 안 쓴다

```text
src_* 이벤트 281 개 -> window_end -> C event_accumulator 전송
   -> tensor_start -> npu_axi.hw_start -> 추론
   -> RESULT  x=36 y=28 score=8 cycle=125845   (golden 과 동일)
```
PS 는 그 사이 `CTRL` 을 한 번도 안 건드린다. 그러고도 FRAME 1/2 (PS-managed) 와
**같은 좌표**가 나온다.

> **함정 하나 — FRAME 3 에서 `check_tensor` 를 부르면 안 된다.**
> `u_buf0` 은 입력 전용이 아니라 act_buf ping-pong 의 한쪽이다
> (`rtl/npu/npu_datapath.v:96` `b0_we = ext_we ? 1'b1 : (buf_sel & cv_we)`).
> 추론이 돌면 중간 activation 이 덮어쓴다. FRAME 1/2 는 START **전에** 봐서
> 괜찮지만 Direct START 는 전송 직후 바로 돌기 때문에 볼 틈이 없다.
> 실제로 처음 넣었을 때 `mism=171` 로 FAIL 이 났고 원인이 이것이었다.
> 텐서가 맞았다는 증거는 RESULT 가 golden 과 같다는 것이다.

## 15.3 호스트 검증

| | 이전 | **이후** |
|---|---:|---:|
| `sw` `make test` (`test_driver`) | 45 | **76 check** |
| `sw` `make cpu` (`test_cpu_baseline`) | 21 | **21 check** |
| `sw` `make arm` (cortex-a9 크로스컴파일) | 통과 | 통과 |

늘어난 31 check 는 §10 상태 RO 디코드 16 + §11 Direct START 15 다.
`sw/sim/npu_mock.c` 를 RTL 과 같은 계약으로 같이 고쳤다 — 안 고치면
목이 옛 계약을 검사해서 **거짓 통과**한다 (개발 지침의 회귀 주의사항).

`npu_test.c` 의 `#if HAVE_TIMER` 구간은 `make arm` 이 `-DNPU_NO_XIL` 로 빌드해서
안 밟는다. 그래서 stub 헤더로 **양쪽 Vitis 경로를 따로 문법 검사**했다.

```bash
gcc -std=c99 -Wall -Wextra -fsyntax-only -I. -I<stub> sw/npu_test.c        # classic
gcc -std=c99 -Wall -Wextra -fsyntax-only -DSDT -I. -I<stub> sw/npu_test.c  # 통합(SDT)
```
둘 다 통과.

## 15.4 배치배선 실측 (2026-08-28, `ps_start_accept` 반영 최종본)

전부 `source $HOME/xilinx/Vivado/2024.2/settings64.sh` 후 `build/` 에서 실행.
5 종 전부 `rc=0`.

| | A 단독 BD | **+ C 전 기능 BD** | + C `-nortlim` | top_system OOC | **top_system_c OOC** |
|---|---:|---:|---:|---:|---:|
| LUT | **1462** (2.75%) | **2320** (4.36%) | 2162 (4.06%) | 1087 (2.04%) | 1974 (3.71%) |
| FF | **1393** (1.31%) | **2187** (2.06%) | 2054 (1.93%) | 851 (0.80%) | 1692 (1.59%) |
| BRAM | 8 (5.71%) | 12 (8.57%) | 12 (8.57%) | 8 (5.71%) | 12 (8.57%) |
| DSP | 12 (5.45%) | 18 (8.18%) | 18 (8.18%) | 12 (5.45%) | 18 (8.18%) |
| **WNS** | **+1.136 MET** | **+0.732 MET** | **+0.745 MET** | **+0.662 MET** | **+0.155 MET** |
| WHS | +0.044 | +0.042 | +0.038 | +0.051 | +0.048 |

근거 (전부 2026-08-28 12:2x~12:35 재생성):
`results/bd_util.rpt` · `bd_timing.rpt` · `bd_util_cfull.rpt` · `bd_timing_cfull.rpt` ·
`bd_util_cfull_nortlim.rpt` · `bd_timing_cfull_nortlim.rpt` ·
`top_system_impl_util.rpt` · `top_system_impl_timing.rpt` ·
`top_system_c_impl_util.rpt` · `top_system_c_impl_timing.rpt`

> **하루 안에 두 번 측정했다.** 오전 판(`ps_start_accept` 없음)은
> `+C` LUT 2326 / WNS +0.489 였다. `ps_start_accept` 는 조합 논리만 늘리는데
> LUT 이 오히려 6 줄고 WNS 가 +0.243 늘었다. **배치 변동이다.**
> 이런 폭의 흔들림이 정상 범위라는 뜻이기도 하다 — WNS 를 소수 셋째 자리까지
> 비교해서 "좋아졌다/나빠졌다" 를 논하지 마라. **MET 인지만 본다.**

### 15.4.1 v09 (2026-08-27) 대비 FF 증분 — **내역이 정확히 맞는다**

| | v09 | **v09 + CR A-003** | Δ FF |
|---|---:|---:|---:|
| A 단독 BD | 1392 | **1393** | **+1** |
| + C 전 기능 BD | 2134 | **2187** | **+53** |
| top_system OOC | 849 | **851** | **+2** |
| top_system_c OOC | 1690 | **1692** | **+2** |

빌드마다 증분이 다른 게 이 표의 핵심이다.

```text
A 단독 BD  +1  : ctrl_hw_start_en 만 남는다.
                 hw_start 가 상수 0 이라 hw_start_pulse 는 통째로 최적화된다.

OOC 2 종   +2  : ctrl_hw_start_en + hw_start_pulse.
                 상태 32bit x2 는 OOC 에서 원래 포트라 FF 수가 안 변한다.

+ C BD    +53  :  +2  ctrl_hw_start_en, hw_start_pulse          (npu_axi 신규)
                  +32 servo_pos_stat_r [31:0]                   (전 bit live)
                  +17 control_stat_r [16:0]
                      ([31:17] 은 상수 0 이라 15 개는 여전히 제거된다)
                  +2  runtime_limits_active_q, runtime_limit_fault_q
                      (rtl/control/dual_head_control.v:130-131)
                  ------------------------------------------------
                  = 53   실측과 일치
```

마지막 `+2` 가 처음에 안 맞던 부분이다. `runtime_limits_active` 와
`runtime_limit_fault` 는 **`c_event_control_top.v:305-306` 의 `control_stat`
에서만 쓰인다.** v09 BD 에서는 `control_stat` 자체가 소비처 없는 출력 포트라
통째로 죽었고, 그래서 이 두 레지스터도 같이 제거돼 있었다.
0x58/0x5C 를 AXI 에 연결하니 **C 안쪽의 죽어 있던 FF 2 개까지 되살아났다.**

> **즉 `+ C 전 기능 BD` 의 FF 가 늘어난 건 기능이 늘어서가 아니다.**
> v09 때 최적화로 사라졌던 상태 레지스터가 이제 실제로 PS 에게 읽히기 때문이다.
> 리소스가 늘었다고 보고하되 원인을 "Direct START 때문" 으로 적으면 틀린다.

### 15.4.2 크리티컬 패스 — CR A-003 논리는 상위 경로에 아예 없다

**BD `-cfull`** (`results/bd_timing_cfull.rpt`):

```text
Slack (MET) : 0.732 ns
  Source      : u_c/u_dual_head_control/camera_pan_cmd_reg_reg[5]/C
  Destination : u_c/u_dual_head_control/u_camera_pan_pwm/scaled_reg_reg[12]/D
  Data Path Delay : 9.066 ns  (logic 4.943 54.5% / route 4.123 45.5%)
  Logic Levels    : 4  (DSP48E1=1 LUT3=1 LUT5=1 LUT6=1)
```

C 의 Servo PWM 폭 계산(곱셈 1 단)이다. **논리 4 단짜리 짧은 경로**이고
v08 시절의 `q_safe_limit2_reg[22] → on_count_reg[4]` **14 단 / 10.195 ns**
runtime-limit cone 과는 완전히 다른 경로다. 그 cone 은 사라졌다.

같은 리포트의 상위 setup 경로 4 개 endpoint:

```text
1. u_c/u_dual_head_control/u_camera_pan_pwm/scaled_reg_reg[12]/D   (+0.732)
2. u_a/hb_cnt_reg[8]/D                                             (heartbeat 카운터)
3. u_c/u_event_accumulator/r1_a_reg[7]/CLR                         (reset fanout)
4. u_c/u_dual_head_control/u_laser_head/laser_pan_target_reg[5]/CLR (reset fanout)
```

**`hw_start` / `servo_pos_stat` / `control_stat` / `rdata_r` 는 리포트에 한 번도
안 나온다** (`grep -c` = 0). 이번에 넣은 논리는 타이밍에 관여하지 않는다.

> 오전 판에서는 최악 경로가 A 의 Requantizer 덧셈 체인
> (`u_req/sum3_reg[24]` → `q_reg[4]`, 20 단)이었다. 지금은 C 의 PWM 스케일러다.
> **9 ns 대 경로가 여럿이라 배치에 따라 1 등이 바뀐다.** 어느 쪽이든
> CR A-003 과 무관하고 둘 다 MET 다.

**A 단독 BD** : `u_npu/u_ctrl/cfg_s2_reg` → `u_buf0` 주소, +1.136 MET.

**top_system_c OOC** 만 성격이 다르다 (`top_system_c_impl_critpath.rpt`):

```text
Slack (MET) : 0.155 ns
  Source      : s_axi_aresetn          <- OOC 입력 포트
  Destination : q_safe_limit_reg[0]/R
  Data Path Delay : 8.305 ns  (logic 0.124 1.5% / route 8.181 98.5%)
  Logic Levels    : 1  (LUT1=1)
```

**논리 1 단에 배선이 98.5%.** 실제 논리가 아니라 OOC 인공물이다.
`run_impl_cfull.tcl` 이 OOC 입력에 `set_input_delay 2.000` 을 걸고,
`s_axi_aresetn` 이 어디에 놓일지 모르는 채로 reset fanout 을 타서 그렇다.
목적지가 매 빌드 달라진다 (`r_scratch_reg` → `arm_sync_reg` → `q_safe_limit_reg`).
BD 에서는 같은 reset 이 `rst_ps7_100M` 에서 나오고 배치기가 제대로 놓는다.

> **판정은 BD 수치로 한다.** 보드에 굽는 건 BD 산출물이다.
> OOC 는 "C 를 전부 포함하면 자원이 얼마인가" 를 보는 용도다 (§12.8).
> OOC WNS 가 +0.531 → +0.164 → +0.155 로 내려간 것도 전부 같은 reset fanout
> 인공물의 배치 변동이다. **논리가 무거워진 게 아니다.**

## 15.5 산출물 지문

전부 2026-08-28 12:2x~12:35 재생성. `md5sum` / `stat -c%s`.

| 파일 | byte | md5 | 용도 |
|---|---:|---|---|
| `results/npu_soc.bit` | 4045674 | `a4b3c510a45c7c1aad876be95bb7be75` | A 단독 |
| `results/npu_soc.xsa` | 425298 | `e36274f29139be40cfd635e0c09b7e2d` | A 단독 Vitis 입력 |
| **`results/npu_soc_cfull.bit`** | 4045674 | **`7209bd3f006e514f14a6e3c15479f0fa`** | **보드용 정식 (전 기능)** |
| `results/npu_soc_cfull.xsa` | 461798 | `f21ff9656aa4beed816e8e09d3538a6d` | 전 기능 Vitis 입력 |
| `results/npu_soc_cfull_nortlim.bit` | 4045674 | `658507e758987fbc55fceb99c64da874` | 디버그 전용 |
| `results/npu_soc_cfull_nortlim.xsa` | 449424 | `ca54d17ce083a1379deb35a3227b44ba` | 디버그 전용 |
| **`results/npu_test.elf`** | 232960 | **`2e19eb010604fcff978f5944b2f33fcb`** | **보드 자체시험 (a_soc_v02, STEP 6 타이머 수정본)** |

ELF 는 통합(Unified) Vitis 로 다시 빌드했다 (`vitis -s sw/build_vitis_unified.py`,
입력 XSA = `results/npu_soc.xsa`).

> ⚠ **여기 있던 "링크에 `-lxiltimer` 가 들어간다 — STEP 6 타이머 경로가 SDT 쪽이라는
> 뜻이다" 는 문장은 틀렸다. 지웠다.** 링크 줄에 `-lxiltimer` 가 있어도 그 라이브러리의
> **어느 멤버가 실제로 끌려왔는지는 별개**다. 08-28 보드 1 차 시험에서 tick 이 0 으로
> 나온 원인이 정확히 이것이었다. 상세는 **§16**. `.elf` 크기·md5 도 그때 바뀌었다
> (227724 / `1776134b…` → 232960 / `2e19eb01…`).

> **폐기된 지문 — 이 값이 보이면 낡은 파일이다.**
>
> | 시점 | `npu_soc.bit` | `npu_soc_cfull.bit` | `npu_test.elf` |
> |---|---|---|---|
> | `c_control_v08` | — | `d010eb3a…` **VIOLATED** | — |
> | `c_control_v09` (08-27) | `e0e008ca…` | `0c65413f…` | `4854670d…` |
> | CR A-003 오전 판 (08-28) | `a0ff6f0d…` | `a2849669…` | `6e03dba1…` |
> | CR A-003 최종 (08-28 12:35) | `a4b3c510…` | `7209bd3f…` | `1776134b…` **STEP 6 타이머 FAIL** |
> | **STEP 6 타이머 수정 (08-28 16:xx)** | **`a4b3c510…`** | **`7209bd3f…`** | **`2e19eb01…`** |
>
> **`.bit` 은 안 바뀌었다.** STEP 6 수정은 `sw/npu_test.c` 하나뿐이라 `.elf` 만 새것이다.
>
> `_nortlim` 도 매번 같이 굽는다 (`4014f363…` → `78607338…` → `93b04019…` → 현재 `658507e7…`).
> **`.bit` 과 `.elf` 는 반드시 짝으로 갱신해라.** VERSION 이 `0x4E50_0101` 로
> 올라가서 옛 조합은 STEP 1 에서 멈춘다 (그게 의도한 동작이다).

`RUNTIME_LIMIT_SUPPORT=0` 빌드 실측 (참고용):
LUT **2162** / FF **2054** / BRAM 12 / DSP 18 / WNS **+0.745** / WHS +0.038 MET

> **전 기능(+0.732) 과 `-nortlim`(+0.745) 이 사실상 같다.** v08 때는
> 이 둘이 -0.157 대 +0.617 로 갈렸다. 런타임 SAFE_LIMIT 경로가 이제
> 크리티컬 패스와 무관하다는 뜻이다. `-nortlim` 을 쓸 타이밍상의 이유는 없다.
> 기능 격리 디버그용으로만 남긴다.

## 15.6 아직 안 끝난 것

> **이 표는 2026-08-28 시점 기록이다. 현재 상태는 §17.12 를 봐라.**
> `model_v04` 행은 2026-08-30 에 해소됐다 — B 는 `model_v04_demo_masked_radius1_x1`
> 을 냈고 (§17), **B 파트는 COMPLETE** 다 (§17.9.0).

| 항목 | 상태 | 막고 있는 것 |
|---|---|---|
| **보드 재시험** | **1 차 실시 → STEP 6 FAIL → ELF 수정 완료, 재시험 대기** | 사람이 보드 앞에 앉아야 한다. `docs/PHASE4_BOARD_TEST_GUIDE.md` · **§16** |
| PS CPU Baseline 실측 | **미실시** | 위와 같음. STEP 6 코드는 두 번 고쳤다 (§15.7.1 · **§16**) |
| PS→PL Event Bridge | **미착수** | `CHANGE_REQUEST_A_004` **[대기]** — C 승인 필요 |
| `WINDOW_SRC` 0 → 1 | **보류** | 위 Bridge 없이는 못 켠다 |
| `model_v04` | **B 대기** (**해소 → §17**) | `A_TO_B_V05_RETRAIN_REQUEST_001.md` |
| C 실물 측정값 | **C 대기** | `A_TO_C_V02_REQUEST_001.md` |

> **이번 §15 는 RTL/SW 구현과 시뮬·배치배선 검증까지다. 보드 실측은 안 들어 있다.**
> `results/board_uart_log.txt` 는 v01 dummy weight 시절 값이다. 폐기 대상이고
> 새 보드 시험에서 덮어써야 한다. 그 전까지 그 파일의 숫자를 인용하지 마라.

## 15.7 같이 고친 A 자체 결함 3 건

### 15.7.1 STEP 6 이 조용히 `0 us` 를 찍던 문제

`sw/npu_test.c` step 6 은 `n` 회 돌고 나눠서 us 를 찍었다. 타이머가 안 돌면
`t1 == t0` 이 되고, 그러면 **`0 us` 가 정상 측정값처럼 찍혔다.**
`0 us` 는 측정값이 아니라 고장이다. 그 둘을 구분하게 고쳤다.

```text
1. 0 < tick < 1e6 (약 3 ms @333 MHz) 이면 "구간이 짧은 것" 이다.
   반복 횟수를 4 배씩 늘려 다시 잰다 (최대 4096 회)
2. tick == 0 이면 "타이머가 죽은 것" 이다. 횟수를 늘리지 않고
   chk() 로 [FAIL] 을 남긴 뒤 STEP 7 까지 바로 간다
3. raw tick 과 tick/sec 를 같이 찍어 원인을 UART 로 볼 수 있게 했다
4. NPU 기준값 1258 us 상수를 지우고 CYCLE_CNT 실측값을 읽어 환산한다 (§35)
```

> ⚠ **2 번은 08-28 보드 1 차 시험 뒤에 고친 것이다.** 초판은 tick 이 0 이어도
> 1 번 규칙을 그대로 적용해 `16 -> 64 -> 256 -> 1024 -> 4096` 까지 올라갔다.
> 타이머가 죽은 상태에서는 4096 회를 다 돌아도 결국 0 이고, 그 동안 보드가
> 멈춘 것처럼 보인다. 실제로 그렇게 됐다. **§16** 참고.

`xil_printf` 는 `%llu` / `%f` 를 모른다. 그래서 tick 을 `(unsigned)` 로 줄여 찍는다
(333 MHz 기준 u32 는 약 12.8 초까지 담으므로 이 측정에는 충분하다).

> **여전히 실측값은 없다.** 코드만 고쳤다. 숫자는 보드에서 나온다.
> 08-28 보드 1 차 시험은 이 STEP 에서 FAIL 했고 (tick 0), 원인·수정은 **§16** 이다.
> B 가 준 x86 값(FP32 0.327 ms / INT8 0.727 ms)은 **PC 수치라 발표에 쓰면 안 된다.**

### 15.7.2 STEP 2 가 `0x58` 을 "미정의 Offset" 으로 시험하던 문제

`0x58` 이 실제 Register 가 됐으므로 미정의 Offset 시험을 **`0x60`** 으로 옮겼다.
안 옮겼으면 `0x58` 을 읽어 0 을 기대하다가 전 기능 비트스트림에서 FAIL 이 났을 것이다.
`tb_npu_axi` 의 `UNKNOWN` 상수도 같이 `0x58` → `0x60` 으로 옮겼다.

> ⚠ **같은 사고가 CR A-004 에서 또 난다.** 그 CR 은 `0x60 EVENT_IN` 을 요청한다.
> 구현하는 날 `UNKNOWN` 을 **`0x64`** 로 다시 옮겨야 한다. 안 옮기면 `0x60` 이
> WO Register 라 read 가 어차피 0 이고 이 시험이 **조용히 무의미해진다.**
> 두 소스에 경고 주석을 박아 뒀고 (`tb_npu_axi.v` localparam, `npu_test.c` STEP 2),
> `CHANGE_REQUEST_A_004` §3.1 과 §5.1 체크리스트 0 번에도 넣었다.

### 15.7.3 Direct START 인수인계 cycle 의 동시성 구멍

초판 `ps_start_accept` 누락. 상세와 수정·검증은 **§15.2.1.1** 에 있다.
요약: 무장 해제+START write 와 `hw_start` 가 같은 cycle 에 겹치면 내부 pulse
두 개가 동시에 1 이 됐다. 이중 추론은 없었지만 HW 프레임 시작 1 건이 흔적 없이
사라졌다. 이제 배타성을 RTL 이 강제하고 진 쪽은 `STATUS.ERROR` 로 남는다.

### 15.7.4 STEP 7 신설 — 어느 비트스트림이 올라갔는지 UART 로 알려준다

`0x0C` / `0x58` / `0x5C` 가 전부 0 이면 C 논리가 없는 `npu_soc.bit` 다.
값이 있으면 `npu_soc_cfull.bit` 계열이다. 그걸 UART 에 찍는다.
비트스트림을 섞어 굽는 사고를 여기서 잡는다.

FAIL 로 보는 건 딱 두 가지다.

```text
[FAIL] CONTROL_STAT.LASER_EN 이 1 이다
       자체시험 중 SW1(P15) 은 DOWN 이므로 물리 Arm 이 0 이고,
       그러면 laser_en 은 어떤 조건에서도 0 이어야 한다 (spec §17)
[FAIL] CONTROL_STAT [31:17] 이 0 이 아니다
       배선이 틀렸거나 옛 비트스트림이다
```

A 단독 비트스트림에서 값이 0 인 것은 **FAIL 이 아니다.** C 논리가 없을 뿐이다.

---

# 16. STEP 6 SDT Global Timer — 보드 1차 시험 FAIL 과 수정 (2026-08-28)

**보드에 처음 올려서 처음 나온 실측 실패다.** 시뮬·호스트·배치배선은 전부 통과했는데
보드에서만 떨어졌다. 그래서 §15 와 분리해 따로 남긴다.

지시서: `docs/STEP6_SDT_TIMER_FIX_GUIDE.md`

## 16.1 1차 시험에서 나온 것 (수정 전 FAIL 근거)

| 항목 | 결과 |
|---|---|
| STEP 1~5 | PASS |
| STEP 6 CPU INT8/FP32 **결과 정합성** | PASS |
| STEP 6 `tick/sec` | `333333343` (= CPU 666.67 MHz / 2. 값 자체는 정상) |
| STEP 6 INT8 구간 tick | **0** |
| STEP 6 FP32 구간 tick | **0** |
| 최종 | **FAIL 2 건** (`전역 타이머가 돈다` ×2) |

> **원본 UART 로그가 저장소에 없다.** 위 표는 지시서
> `docs/STEP6_SDT_TIMER_FIX_GUIDE.md` 머리표와 §1 에 적힌 증상을 옮긴 것이다.
> `results/board_uart_log.txt` 는 2026-08-24 v01 dummy 시절 파일이고
> 이 실패와 무관하다. **원본 캡처가 나오면 `results/` 에 넣고 여기서 인용해라.**
> 없는 로그를 만들어 채우지 않는다 (§35).

**`0 us` 가 아니라 `[FAIL]` 로 떨어진 것 자체는 §15.7.1 수정이 제대로 먹은 것이다.**
예전 코드였으면 `0 us` 를 정상 측정값처럼 찍고 통과했을 것이다.

## 16.2 원인 — 링크 줄에 `-lxiltimer` 가 있어도 소용없다

Zynq A9 의 Global Timer 는 **enable 을 따로 써야 Counter 가 돈다.**
BSP 에서 그걸 하는 곳은 하나뿐이다.

```text
xiltimer_v2_1/src/core/default_timer/globaltimer_sleep_zynq.c

  :141  void XTime_GetTime(XTime *)          <- Counter read 전용. enable 안 건드림
  :74   static void XGlobalTimer_Start(...)  <- 여기서 GTIMER_CONTROL <- 0x1
  :116      if (FALSE == IsSleepTimerStarted) { XGlobalTimer_Start(...); }
            ^ XGlobalTimer_ModifyInterval() 안. 즉 sleep 경로에서만 불린다
```

`XGlobalTimer_Start` 는 `static` 이고, 유일한 호출자
`XGlobalTimer_ModifyInterval` 은 `XilSleepTimer_Init()` 이 함수 포인터로 걸어준다.
그 `XilSleepTimer_Init` 은 `xiltimer.c` 의
`__attribute__((constructor)) xtimerinit()` 이 부른다.

**예전 ELF 는 `XTime_GetTime` 만 참조했다.** 그러면 정적 라이브러리에서
`globaltimer_sleep_zynq.o` 만 끌려오고 **`xiltimer.o` 는 안 끌려온다.**
constructor 가 `.init_array` 에 안 들어가니 `XilSleepTimer_Init` 도 안 돌고,
`XGlobalTimer_ModifyInterval` 은 심볼만 남은 채 **아무도 안 부른다.**
결과: `GTIMER_CONTROL` 이 0 인 채 Counter 가 0 에 고정.

> **여기가 진짜 교훈이다.** §15.5 에는 "링크에 `-lxiltimer` 가 들어간다 —
> STEP 6 타이머 경로가 SDT 쪽이라는 뜻이다" 라고 적혀 있었다. **틀렸다.**
> `-l` 이 걸려 있는 것과 그 라이브러리의 **어느 멤버가 실제로 링크됐는가**는
> 다른 얘기다. 정적 라이브러리는 참조된 심볼이 든 `.o` 만 끌어온다.
> 앞으로 라이브러리 링크 여부로 기능 동작을 추론하지 마라. `nm` 으로 확인해라.

## 16.3 수정 — `sw/npu_test.c` 하나

RTL·Register Map·XSA·Bitstream 무변경. C 소유 파일 무변경. §22 대상 아님.

| # | 수정 | 내용 |
|---|---|---|
| 1 | SDT include | `#include "sleep.h"` 추가 (`xiltimer.h` / `xtimer_config.h` 옆) |
| 2 | 측정 전 1 회 | STEP 6 `#if HAVE_TIMER` 진입 직후 `#ifdef SDT` → **`usleep(1);`** |
| 3 | tick 0 정책 | 첫 측정 `dt == 0` 이면 반복을 **안 늘리고** FAIL 로 끝낸다 |

`usleep(1)` 한 번이 두 가지를 동시에 해결한다.

1. `usleep` → `XilTimer_Sleep` → `XGlobalTimer_ModifyInterval` → `XGlobalTimer_Start`
   로 이어져 **Timer 가 켜진다**
2. `usleep` 이 `xiltimer.c` 안에 있으므로 **`xiltimer.o` 가 링크되고**,
   같은 파일의 `xtimerinit()` constructor 가 `.init_array` 에 들어온다

`XilTimer_Sleep()` 은 내부 함수라 public header 에 prototype 이 없다.
직접 부르지 말고 `sleep.h` 의 `usleep()` 을 쓴다.

수정 3 은 지시서 §3.3 대로다. 타이머가 죽었는데 `16 → 64 → 256 → 1024 → 4096`
까지 올라가면 A9 가 INT8/FP32 추론을 각 4096 회 돌고도 결국 0 을 얻는다.
그 동안 보드는 멈춘 것처럼 보인다. **1 차 시험에서 실제로 그랬다.**
결과 정합성 검사는 시간 측정 **전에** 이미 1 회 하므로, 여기서 반복을 생략해도
기능 검증 범위는 안 줄어든다.

## 16.4 대조실험 — `usleep(1)` 한 줄이 원인이 맞는지

**`usleep(1);` 만 주석 처리하고 같은 스크립트로 다시 구웠다.** 나머지는 전부 동일.

| | `usleep(1)` 없음 | `usleep(1)` 있음 |
|---|---|---|
| `usleep` | **심볼 없음** | `00102dfc T usleep` |
| `XilTimer_Sleep` | **심볼 없음** | `00102e30 T XilTimer_Sleep` |
| `xtimerinit` | **심볼 없음** | `0010358c T xtimerinit` |
| `.init_array` | `d9041000` (**1 칸**) | `d9041000 8c351000` (**2 칸**) |
| `XTime_GetTime` | `00102d4c T` (있음) | `00102d54 T` (있음) |
| `XGlobalTimer_ModifyInterval` | `00102c90 t` (있음, **호출자 없음**) | `00102c98 t` (있음) |
| text | 72561 | 72849 |
| md5 | `1121dd87bb68b1371b24ca3178a6f46b` | `2e19eb010604fcff978f5944b2f33fcb` |

`.init_array` 두 번째 칸 `0x8c351000` → little-endian **`0x0010358c` = `xtimerinit`**.
`nm` 주소와 정확히 일치한다. 첫 칸 `0x001004d9` 는 `frame_dummy` (`001004d8 t` + Thumb bit).

**`XGlobalTimer_ModifyInterval` 이 두 빌드 모두에 있다는 게 핵심이다.**
심볼이 있다고 도는 게 아니다. `usleep` 이 없으면 그 함수를 부르는 경로 자체가
없어서 `XGlobalTimer_Start` 가 영원히 안 불린다.

지시서 §4 완료 조건 대조:

```text
[OK] XTime_GetTime, usleep, xtimerinit 이 ELF 에 존재
[OK] .init_array 에 frame dummy 외 constructor 항목이 추가됨 (1 칸 -> 2 칸)
[OK] make test 76 check / make cpu 21 check / make arm 통과
[OK] 새 ELF md5 를 integration_manifest.md 와 보드 가이드에 반영
```

## 16.5 새 ELF 지문

```text
results/npu_test.elf   232960 byte   2e19eb010604fcff978f5944b2f33fcb
  (이전: 227724 byte  1776134b3850f9c9a76a241747decc42  <- STEP 6 FAIL 판)
```

**같은 소스로 3 회 빌드해서 md5 가 3 회 모두 같았다.** 재현성 확인.

`.bit` 은 안 바뀌었다. 보드에는 `results/npu_soc_cfull.bit`
(`7209bd3f006e514f14a6e3c15479f0fa`) 를 그대로 쓰고 **`.elf` 만 새로 내린다.**
`VERSION` 도 `0x4E50_0101` 그대로다.

호스트 재검증: `test_driver` **76 check** / `test_cpu_baseline` **21 check** /
`make arm` (cortex-a9) 전부 통과. RTL 은 건드리지 않았으므로 회귀 재실행 없음.

## 16.6 아직 안 끝난 것

| 항목 | 상태 |
|---|---|
| STEP 1~7 보드 재시험 | **미실시.** 사람이 보드 앞에 앉아야 한다 |
| PS CPU INT8/FP32 실측 us | **없다.** 위가 끝나야 나온다 |
| `results/board_uart_log.txt` | **v01 dummy 시절 파일.** 재시험 로그로 덮어써야 한다 |
| 1 차 FAIL 원본 UART 캡처 | 저장소에 없다. 있으면 `results/` 에 넣고 §16.1 에서 인용 |

재시험 판정 기준은 지시서 §5 와 `docs/PHASE4_BOARD_TEST_GUIDE.md` §6.6 에 있다.
핵심은 **INT8/FP32 tick 이 둘 다 0 보다 커야 한다**는 것 하나다.

> **CPU 시간은 보드에서 나온 값만 적는다.** 예상값·PC 값을 미리 쓰지 마라 (§35).

---

# 17. B `model_v04_demo_masked_radius1_x1` 후보 통합 (2026-08-30)

> **한 줄:** B 승인 후보를 A 저장소에 반영하고 RTL·SW·Vivado 를 전량 재빌드했다.
> **골든이 `score=8` → `score=43` 으로 바뀌었다.** `x`/`y`/`cycle` 은 그대로다.
>
> **이것은 `model_v04 FINAL` 이 아니다.** `DEMO_ONLY` / `DEMO_BLUE_01` 후보다.
> 외부 Test 540 개는 평가하지 않았다. **B 최종 포장본은 아직 안 왔다** (§17.8).

## 17.1 무엇을 받았나 — SHA 검증

반영 원본은 **이미 승인된 기존 delivery ZIP** 이다. B 는 재학습이 아니라 최종 포장 중이다.

```text
b_approval_v06_e4_radius1/approval/evidence/b_deliver_v04_demo_masked_radius1_x1.zip
b_approval_v06_e4_radius1/approval/evidence/e4_e2_radius1_x1_checkpoint.pt
```

| 대상 | 승인값 (`A_TO_B_V06_E4_DEMO_FINAL_APPROVAL_001.md` §5) | 실측 | 판정 |
|---|---|---|---|
| delivery ZIP | `9fb9559edb8bdd484056b3186eda21fac706ed66ce94d5423aaaad7e4e820f4a` | 동일 | **일치** |
| FP32 checkpoint | `578d3aaa8ce20ff038c45d290e4b6d8cf6c2ab6ddfcfaed28a5f448754436a96` | 동일 | **일치** |
| 승인서 자체 | `aaae4419e5692492854dd81d12e54c2d1f3e84ffa814a65bacc459b49be66a78` | 동일 | **일치** |

추가로 세 겹을 더 확인했다.

| 검사 | 결과 |
|---|---|
| `approval/manifest.sha256` 전 항목 | **31/31 OK, 0 FAILED** |
| §5 재동결 SHA 중 로컬에 있는 것 (checkpoint · FP32/INT8 metrics · SCORE_TH calibration · ZIP · `color_masked_event_v02_radius1.json` · `color_masked_event.py`) | **7/7 일치** |
| ZIP payload ↔ `B_MODEL_HANDOFF.md` §4.1·§5.1·§5.2 선언 SHA | **24/24 일치, 0 불일치** |

> 선언표의 나머지 3 행(`results/v06_e2_recovery/…` checkpoint·split·calibration)은
> **B 저장소 내부 경로라 ZIP 에 없다.** 그중 checkpoint 는 위 표에서 별도로 확인했다.

## 17.2 계약 대조 — 인터페이스 0 비트 변경

`weights/scales.json`:

```text
model_version                     model_v04_demo_masked_radius1_x1
weight_version / golden / testvec weight_v04 / golden_v04 / testvec_v04
profile_id                        DEMO_BLUE_01
demo_only                         true
input_preprocess                  color_masked_event_v02_radius1
external_test_used_for_selection  false
tensor_order / rounding / shift   CHW / ties_away_from_zero / 24
```

| 계약 항목 | v03 | v04 후보 | 변경 |
|---|---|---|---|
| Input | `64x64x2` signed INT8 CHW | 동일 | **없음** |
| CNN | `2->8->16->32->1`, bias 없음 | 동일 | **없음** |
| Output | `8x8` Heatmap, YX_RASTER FIRST_MAX | 동일 | **없음** |
| 좌표 | `x = cell_x*8+4`, `y = cell_y*8+4` | 동일 | **없음** |
| Weight Layout | OIHW signed INT8 | 동일 | **없음** |
| Requant | Q24 ties-away-from-zero | 동일 | **없음** |
| `SCORE_TH` | 0 | 0 | **없음** |
| `VERSION` | `0x4E50_0101` | `0x4E50_0101` | **없음** |
| AXI Register Map | `0x00`~`0x5C` | 동일 | **한 비트도 안 바뀌었다** |
| Multiplier | `38226 / 58818 / 28102 / 22985` | **`36020 / 93889 / 32112 / 26845`** | 값만 |

**RTL·TB 는 한 줄도 안 고쳤다.** `find rtl tb -name '*.v' -newermt '2026-08-30'` = 0 건.
C 소유 `rtl/event/` 2 종 · `rtl/control/` 6 종 md5 전부 §2.0.2 값 그대로다 (§5.4).
`sw/sim/npu_mock.c` 도 안 고쳤다 — **레지스터 동작이 안 바뀌었기 때문이다.**

## 17.3 반영과 재생성

```bash
# 1) B payload 선별 반영 (weights 6 + case00/01/02 x 6 = 24 파일)
# 2) flat test_vectors/ <- case00 동기화
# 3) 승인 checkpoint -> weights/tiny_cnn_fp32_model_v04_demo_masked_radius1_x1.pt
python3 tools/pack_weights.py            # w_bank0..7.mem  각 770 라인
python3 tools/gen_requant_tv.py          # 3150 cases
python3 tools/gen_test_tensor_c.py test_vectors/case00
python3 tools/gen_int8_weights_c.py      # M=[36020, 93889, 32112, 26845]
python3 tools/dump_fp32_weights.py       # 새 checkpoint 기본 경로 반영
```

`tools/dump_fp32_weights.py` 의 기본 checkpoint 경로를 v03 → v04 로 바꿨다.
`weights/tiny_cnn_fp32_model_v03.pt` 는 **지우지 않고 남겨 뒀다.**

`w_bank0..7.mem` 8 개 전부 실제로 바뀌었다 (파일당 1108~1173 byte 상이).
합성 로그가 8 개를 전부 읽은 것도 확인했다:

```text
INFO: [Synth 8-3876] $readmem data file '.../weights/w_bank0.mem' is read successfully
  ... w_bank1 ~ w_bank7 동일 8 줄
```

### 17.3.1 v03 원본 백업 — 커밋된 적이 없어서 지우면 복구 불가였다

`HEAD` 의 `weights/scales.json` 은 **`model_v01_dummy`** 다. v03 바이트는 워킹트리에만
있었고 커밋되지 않았다. 덮어쓰기 전에 `_v03_backup_uncommitted/` 로 복사했다
(46 파일, 900 KB). `.gitignore` §11 로 추적 제외했다. **파일은 지우지 않는다.**

## 17.4 A 독립 검증 — B 를 믿지 않고 직접 계산했다

### 17.4.1 FP32 checkpoint ↔ INT8 `.mem` 전수 대조

승인 checkpoint 에서 FP32 weight 를 꺼내 `w/weight_scale` 을 ties-away-from-zero 로
양자화하고 B 가 준 `.mem` 과 전수 비교했다.

| Layer | shape | 값 수 | 결과 | `weight_scale` 선언값 vs `max|w|/127` |
|---|---|---:|---|---|
| conv1 | 8×2×3×3 | 144 | **bit-exact** | `0.005654846120` = `0.005654846120` |
| conv2 | 16×8×3×3 | 1152 | **bit-exact** | `0.008311559835` = `0.008311559835` |
| conv3 | 32×16×3×3 | 4608 | **bit-exact** | `0.006309769754` = `0.006309769754` |
| conv4 | 1×32×1×1 | 32 | **bit-exact** | `0.015492738701` = `0.015492738701` |

**5936/5936 전부 일치, maxdiff 0.** 승인 checkpoint 와 배포 INT8 weight 가 같은 모델이다.

### 17.4.2 Integer Golden 독립 재현

RTL 을 쓰지 않고 Python 정수 연산만으로 `conv1~4` 와 argmax 를 다시 계산해
B 가 준 Golden 과 비교했다.

| Case | conv1 | conv2 | conv3 | conv4 | argmax / `result_xy.txt` |
|---|---|---|---|---|---|
| case00 | bit-exact | bit-exact | bit-exact | bit-exact | cell (4,3) → **(36,28) score 43 valid 1** — 일치 |
| case01 | bit-exact | bit-exact | bit-exact | bit-exact | cell (0,0) → **(4,4) score 101 valid 1** — 일치 |
| case02 | bit-exact | bit-exact | bit-exact | bit-exact | cell (0,0) → **(4,4) score 0 valid 0** — 일치 |

**12/12 Golden 파일 bit-exact + result_xy 3/3 일치.**
A 의 규격 해석과 B 의 export 가 같다는 뜻이고, 이건 RTL 검증과 독립된 증거다.

## 17.5 RTL 회귀 — **16 TB × 3 벡터 케이스 = 48/48 PASS**

```bash
./sim/run_sim.sh                                  # flat(=case00)   exit 0
TV_DIR=../test_vectors/case01/ ./sim/run_sim.sh   #                 exit 0
TV_DIR=../test_vectors/case02/ ./sim/run_sim.sh   #                 exit 0
```

| 케이스 | 판정 TB | `[FAIL]` | `tb_npu_full` 결과 | cycle |
|---|---:|---:|---|---:|
| flat (= case00) | 16 | **0** | `x=36 y=28 score=43 valid=1` (exp 동일) | 125845 |
| case01 | 16 | **0** | `x=4 y=4 score=101 valid=1` (exp 동일) | 125845 |
| case02 | 16 | **0** | `x=4 y=4 score=0 valid=0` (exp 동일) | 125845 |

**합계 48/48, 전체 `[FAIL]` 0 줄, exit code 3/3 = 0.**

check 수는 목표치를 전부 유지했다.

| TB | check | 목표 |
|---|---:|---|
| `tb_npu_requant` | 3150 cases | 유지 |
| `tb_npu_pe` | 300 MAC | 유지 |
| `tb_npu_conv_dense` | Conv1 8192 byte | 유지 |
| `tb_npu_full` | Conv1/2/3/4 + Argmax 전수 | 유지 |
| `tb_npu_axi` | **120** | 120 유지 |
| `tb_top_system` | **27** | 27 유지 |
| `tb_top_system_c` | **37** | 37 유지 |
| C 이식본 9 종 합 | **223** | 223 유지 |

C 이식본 내역: `event_adapter` 23 · `event_accumulator` 14 · `event_pipeline` 15 ·
`servo_pwm` 6 · `tracking_controller` 30 · `laser_head_controller` 27 ·
`laser_interlock` 38 · `dual_head_control` 43 · `c_event_control_top` 27 = **223**.

> **`tb_top_system_c` FRAME 1/2 가 이번 통합의 핵심 증거다.** C 의 Event Stream
> (evt=1485, drop=0) 으로 Tensor 를 만들어 NPU 에 넣었고 `X=36 Y=28 score=43
> cycle=125845` 가 나왔다. **A+C 실물 경로에서도 새 골든이 재현된다.**

## 17.6 호스트·CPU·ARM 검증

| 시험 | 명령 | 결과 |
|---|---|---|
| PS 드라이버 | `cd sw && make test` | **76 check PASS** (`x=36 y=28 score=43 cycle=125845`) |
| CPU Baseline 정합성 | `cd sw && make cpu` | **21 check PASS** |
| ARM 크로스컴파일 | `cd sw && make arm` | **PASS** (cortex-a9) |

`make cpu` INT8 결과가 3 케이스 전부 Golden 과 정확히 같다.

```text
case00  INT8 x=36 y=28 score=43   (golden 동일)   FP32 참고 42.6295
case01  INT8 x=4  y=4  score=101  (golden 동일)   FP32 참고 327.3334
case02  INT8 x=4  y=4  score=0    (golden 동일)   FP32 참고 0.0000
```

> **case01 의 FP32 327 은 오류가 아니다.** 합성 경계 텐서라 Activation Scale 보정
> 범위 밖이고 INT8 은 clamp 된다. 그래서 `test_cpu_baseline` 도 FP32 는 참고값으로만
> 찍고 판정하지 않는다.

## 17.7 배치배선·비트스트림 — 전 항목 100 MHz MET

7 종 전부 `rc=0`, `^ERROR:` **0 줄**.

| 대상 | LUT | FF | BRAM | DSP | WNS | WHS | 근거 |
|---|---:|---:|---:|---:|---:|---:|---|
| BD **A 단독** | 1465 (2.75%) | 1393 (1.31%) | 8 | 12 | **+1.203** | +0.044 | `bd_util.rpt` · `bd_timing.rpt` |
| BD **+C 전 기능** | **2324 (4.37%)** | **2188 (2.06%)** | **12** | **18** | **+0.618 MET** | +0.043 | `bd_util_cfull.rpt` · `bd_timing_cfull.rpt` |
| BD +C `-nortlim` (디버그) | 2164 | 2055 | 12 | 18 | +0.929 | +0.044 | `bd_*_cfull_nortlim.rpt` |
| OOC `npu_core` 합성추정 | 615 | 278 | 8 | 12 | +1.455 | — | `npu_core_util.rpt` · `npu_core_timing.rpt` |
| OOC `npu_core` 배치배선 | 573 | 278 | 8 | 12 | +0.752 | +0.122 | `npu_core_impl_*.rpt` |
| OOC `top_system` | 1085 | 851 | 8 | 12 | +1.059 | +0.050 | `top_system_impl_*.rpt` |
| OOC `top_system_c` | 1975 | 1693 | 12 | 18 | +0.197 | +0.106 | `top_system_c_impl_*.rpt` |

**6 개 타이밍 리포트 전부 `All user specified timing constraints are met.`**

### 17.7.1 v03 대비 — Weight ROM 구조가 같으니 변동이 없어야 정상이다

| 대상 | v03 (08-28) | v04 (08-30) | Δ |
|---|---|---|---|
| BD A 단독 LUT / FF | 1462 / 1393 | 1465 / 1393 | **+3 / 0** |
| BD +C LUT / FF | 2320 / 2187 | 2324 / 2188 | **+4 / +1** |
| BD +C `-nortlim` LUT / FF | 2162 / 2054 | 2164 / 2055 | **+2 / +1** |
| OOC `npu_core` LUT / FF | 574 / 279 | 573 / 278 | **-1 / -1** |
| OOC `top_system` LUT / FF | 1060 / 849 | 1085 / 851 | **+25 / +2** |
| OOC `top_system_c` LUT / FF | 1974 / 1692 | 1975 / 1693 | **+1 / +1** |
| **BRAM / DSP 전 항목** | — | — | **전부 동일** |

Weight 는 BRAM INIT 문자열로만 들어가고 ROM 구조·주소폭·뱅크 수가 그대로라
논리량이 안 바뀌는 게 맞다. **BRAM 8/12, DSP 12/18 이 한 개도 안 움직인 것이 그 증거다.**
LUT ±25 이내는 배치·팩킹 변동이다.

### 17.7.2 크리티컬 패스

| 빌드 | 최악 경로 | 논리단 | 판정 |
|---|---|---:|---|
| BD A 단독 | `u_ctrl/cfg_s2_reg` → `u_dp/u_buf0/mem_reg_0/ADDRBWRADDR[14]` | 10 | MET |
| BD +C 전 기능 | **A 의 Requantizer** `u_req/sum3_reg[24]` → `u_req/q_reg[2]` (CARRY4 15) | 20 | MET |
| OOC `top_system_c` | `s_axi_aresetn` → `u_c/u_event_accumulator/r1_a_reg[10]/CLR` | **1** | MET |

> **OOC `top_system_c` 최악 경로는 또 리셋 팬아웃이다.** 논리 1 단에 **배선 98.504%**,
> `Input Delay 2.000ns`. `run_impl_cfull.tcl` 이 OOC 입력에 거는 인공물이고
> 목적지가 매 빌드 바뀐다 (`r_scratch_reg` → `arm_sync_reg` → `q_safe_limit_reg` →
> 이번엔 `r1_a_reg[10]`). **판정은 BD 수치(`+0.618 MET`)로 한다.** §15.4.2 와 같은 얘기다.

### 17.7.3 CRITICAL WARNING 8 건 — 보드파일 것이고 이번 변경과 무관하다

`bd_a` / `bd_cfull` 각 8 건이 전부 `[PSU-1]`~`[PSU-4]`
(`PCW_UIPARAM_DDR_DQS_TO_CLK_DELAY_*` 음수값) 이고 Zybo 보드 프리셋에서 온다.
BD 생성 시 1 회 + 합성 시 1 회로 같은 4 건이 두 번 찍힌다. `ERROR` 는 0 이다.

## 17.8 산출물 지문 — **전부 새것이다**

| 파일 | 크기 | md5 | 이전 (폐기) |
|---|---:|---|---|
| `results/npu_soc.bit` | 4,045,674 | `a54587d681877b1e52ebb81f916f79a3` | `a4b3c510…` |
| `results/npu_soc.xsa` | 424,652 | `f4dff11507d3be21741b4a4f6ab10006` | `e36274f2…` |
| **`results/npu_soc_cfull.bit`** | 4,045,674 | **`b6119c0402d77d615e59cc3333b03c7a`** | `7209bd3f…` |
| `results/npu_soc_cfull.xsa` | 460,714 | `5b62fa40100f356b5938270187360c4a` | `f21ff965…` |
| `results/npu_soc_cfull_nortlim.bit` | 4,045,674 | `f83ac915f9df525ac26707bf5e689a5e` | `658507e7…` |
| `results/npu_soc_cfull_nortlim.xsa` | 453,838 | `e19ae7d1e69dcdb3a797aff4c6bc044e` | `ca54d17c…` |
| **`results/npu_test.elf`** | 232,960 | **`833eb0fbadd7e92b8536d161cd604a18`** | `2e19eb01…` |

> **이번엔 `.bit` 과 `.elf` 가 둘 다 바뀌었다.** §16 때와 다르다. weight 가 BRAM INIT 로
> 비트스트림에 들어가고 기대값이 `test_tensor.h` 로 ELF 에 들어가기 때문이다.
> **반드시 짝으로 내려라.** `VERSION` 은 `0x4E50_0101` 그대로라 옛 조합이 STEP 1 에서
> 안 걸린다 — **STEP 4 에서 `score` 불일치로 잡힌다.**

### 17.8.1 STEP 6 타이머 수정(§16)이 새 ELF 에도 살아 있는지 확인

```text
arm-none-eabi-nm -an results/npu_test.elf
  00102d54 T XTime_GetTime
  00102dfc T usleep
  00102e30 T XilTimer_Sleep
  0010358c T xtimerinit          <- 이게 있어야 Global Timer 가 돈다

arm-none-eabi-objdump -s -j .init_array results/npu_test.elf
  114008 d9041000 8c351000       <- 2 칸. frame_dummy + xtimerinit
```

새 기대값이 코드에 박힌 것도 확인했다 — `mov r3, #43 @ 0x2b` / `mov r2, #43 @ 0x2b`.
`text` 는 72849 로 같다 (배열 값만 바뀌고 원소 수는 같다).

## 17.9 B 최종 패키지 — **수령·검증 완료** (2026-08-30)

### 17.9.0 A 가 직접 잰 값

수령 위치 `b_approval_v06_e4_radius1/final/` (`.gitignore` §12 로 미추적).

| 항목 | 값 | 누가 확인 |
|---|---|---|
| B status | **COMPLETE** | B 통보 |
| Final ZIP | `b_deliver_v04_demo_masked_radius1_x1_final.zip` (77,374 byte) | — |
| Final ZIP SHA-256 | `1f3034c16214b087798e945bff2c1ad157be496191524637dc159399e7a4b210` | **A 재계산 일치** |
| sidecar `.zip.sha256` | 위와 같은 값 | **A 대조 일치** |
| ZIP 압축 무결성 | `unzip -t` → `No errors detected` | **A 실행** |
| 내부 `manifest/manifest.sha256` | **34/34 OK, 0 FAILED** | **A 실행** |
| ZIP 파일 수 | 35 (manifest.sha256 자신 포함) | **A 확인** |
| `manifest.b_repo_commit` | `1d4421b394e7d675a784ecebd246af718024e142` | **A 확인** |
| `manifest.source_approval_commit` | `487b2a02dcbfb77fb77a6b591b0d20215f1ae3fa` | **A 확인** (승인 기준 커밋과 일치) |
| `manifest.checkpoint_sha256` | `578d3aaa…436a96` | **A 확인** (승인값과 일치) |
| B 저장소 branch | `demo-blue-01-e4-radius1` | manifest |
| **payload ↔ A 통합본 바이트 비교** | **25/25 동일, DIFF 0** | **A 실행 (`cmp`)** |
| flat `test_vectors/` 동기화 | 6/6 동일 | **A 실행** |
| A 재빌드 | **안 함** | 사용자 판정 |

바이트 비교 25 건 = weights 6 + `case00/01/02` 각 6 + checkpoint `.pt` 1.
**전부 `cmp -s` 로 바이트 단위 비교했고 차이가 하나도 없다.**

### 17.9.0.1 commit hash 두 개 — 모순이 아니다

사용자가 전달한 final commit 은 `92e5d7d50b03cc73c31adc5639b4920870f1bb5d` 인데
manifest 안의 `b_repo_commit` 은 `1d4421b394e7d675a784ecebd246af718024e142` 다.
**manifest 가 그 이유를 직접 적어 놓았다:**

```text
b_repo_commit_meaning:
  "본 manifest와 동일 내용의 납품 원본 파일 전부를 포함한 커밋.
   ZIP 자체는 이 커밋 다음 커밋에 기록된다."
```

즉 `1d4421b3…` = payload 커밋, `92e5d7d5…` = ZIP 을 기록한 다음 커밋이다.
`92e5d7d5` 문자열은 패키지 안에 **없다** (`grep` 0 hit) — B 저장소를 봐야 확인되는
값이므로 **A 검증 대상이 아니다.** 위 표에 A 확인란을 비워 둔 이유다.

### 17.9.1 대조표 (수령 시 썼던 것. 이력으로 남긴다)

| 대상 | 기대 SHA-256 |
|---|---|
| FP32 checkpoint | `578d3aaa8ce20ff038c45d290e4b6d8cf6c2ab6ddfcfaed28a5f448754436a96` |
| `weights/conv1_weight_int8.mem` | `dc607e93a9a96093cfb0b45717359ea49aa515c1060ba3b487947eab666f5976` |
| `weights/conv2_weight_int8.mem` | `08972082cde8cde65126139e77ba161202e0262f5810807a24ffbba852c32bd5` |
| `weights/conv3_weight_int8.mem` | `ecd55cc27bc3a65ab702aea7ea869996d8f059792fb90f7f74a419c9bb60b1f8` |
| `weights/conv4_weight_int8.mem` | `80175a34fcecea5989d5b99bfd9ac79b58ff61dd3556473f936a8483c13c056f` |
| `weights/requant_M.mem` | `3a1917a90cbc73002a6ba1484d5a74f8513cb0fa45f27355b95352c7fb69b600` |
| `weights/scales.json` | `d895ac5b22e1ac13f7e02e9fd7af32de8459d91c4ee678f4d28770a39becb45c` |
| `test_vectors/case00/input_event.hex` | `dd4ee096b01e17d270ef21713862055872c527274a35b33a8ff6e70a0c5cdc5d` |
| `test_vectors/case00/conv1_out.hex` | `40ee265af00a26f5b20066b69889a742617ba0ba72d3fd79fd1284bca7345ee0` |
| `test_vectors/case00/conv2_out.hex` | `04da75ef8ed401f6dabc30bafaff10894ee10a4b6ed2baab47d86b6817843d13` |
| `test_vectors/case00/conv3_out.hex` | `ed7e74b004f487d932106bea806d14640f4253ef5e2358f077ebfd2a320a806b` |
| `test_vectors/case00/conv4_out.hex` | `778ef2fc4acdf1925a1be59d3dc04f90a984aa0275d5018835a1cbcbae0799eb` |
| `test_vectors/case00/result_xy.txt` | `b99acb145e04ccfb1f1f5706c27fdc6a7a56165e5ea5db9c5a3d9941d7045b27` |
| `test_vectors/case01/input_event.hex` | `4f5408a7c247678cd03f493217437c1968bb59bc608c17328079911faecaf8d1` |
| `test_vectors/case01/conv1_out.hex` | `fc256bd7b0a33466ff7f2bb9113cc50cd5f0e56617449b0ea0c3f1094ab7935d` |
| `test_vectors/case01/conv2_out.hex` | `1dc721bf592874c90be64442fe8abd1762d46226a9344ec51c59bc233155c83b` |
| `test_vectors/case01/conv3_out.hex` | `9b4c698036ad1942d6c392e5c69b57a1f1728f43964c6320b56d6871e1517663` |
| `test_vectors/case01/conv4_out.hex` | `dbf5bc01949ca90db56ca4a9d3029cdc0d45ee0282e3d44ab680b953a6f8ac2d` |
| `test_vectors/case01/result_xy.txt` | `42ca7551ebc1161f40d4e05d19f775477ef3b36f36f157b10d4ef8d947611273` |
| `test_vectors/case02/input_event.hex` | `05c6c9fbcd84d2088da6dda39a9c008b2b5db0d71fe0945fc10aee7a815b16df` |
| `test_vectors/case02/conv1_out.hex` | `05c6c9fbcd84d2088da6dda39a9c008b2b5db0d71fe0945fc10aee7a815b16df` |
| `test_vectors/case02/conv2_out.hex` | `9b5ee346b05d90d1d624ecfcfb8a45471128a2734fd684cadee0f03a33439cc5` |
| `test_vectors/case02/conv3_out.hex` | `66574729a2d31292bb89122c36f03893f93e797504cfea4f6d4616cd6e6fc402` |
| `test_vectors/case02/conv4_out.hex` | `c50718f4f11455951654fa9f73972527baa9ab61e411a89e381185d116c4d6f0` |
| `test_vectors/case02/result_xy.txt` | `0865f00e202fe7f4bf9e161beb7e32b007d9b8fb3254b9b5d9ce8c24cdb16f0b` |

> `case02` 의 `input_event.hex` 와 `conv1_out.hex` 가 같은 SHA 인 것은 **정상이다.**
> 전 0 입력이라 conv1 출력도 전 0 이고, 두 파일 다 8192 줄 × `"00\n"` = 24576 byte 다.

**하나라도 다르면 통합 결과를 확정하지 말고 즉시 보고한다.**

### 17.9.2 전처리 코드 — **받았다**

승인서 `A_TO_B_V06_E4_DEMO_FINAL_APPROVAL_001.md` §6 이 요구한 파일 2 개가
최종 ZIP 에 들어 있었다.

| 파일 | SHA-256 | 비고 |
|---|---|---|
| `preprocess/color_masked_event.py` | `c02d6993ce7ed92e1a8c86ecdb1cf60c6518780a6a66dd250af97efd0857f0f2` | 442 줄 |
| `preprocess/color_masked_event_v02_radius1.json` | `f6533bc7a8fe97e915ddd8dab7ff397086501a248eb142728c708ab222e47036` | 동결 Config |

JSON 의 SHA 는 승인서 §5 재동결값과 **일치**한다 (이미 §17.1 에서 대조했던 값).

이 둘로 Live 경로를 구현했다 → **§18**.

> **다만 B 원본 `color_masked_event.py` 는 그대로 import 할 수 없다.**
> `build_v06_dataset` / `color_presence_gate` / `dataset` 세 모듈을 부르는데
> **최종 ZIP 에 그 셋이 없다.** 무엇을 A 가 다시 만들어야 했는지는 §18.3.

## 17.10 B 실측 성능 — 원본 파일에서 옮긴 값만

전부 `b_approval_v06_e4_radius1/approval/evidence/` 안의 JSON 에서 읽었다.
**A 가 재측정한 값이 아니다. B 실측이다.**

| 항목 | 값 | 근거 파일 |
|---|---:|---|
| Validation sample | 1128 | `e4_e2_radius1_x1_int8_metrics.json` |
| FP32 Cell Accuracy | `0.9264184397` (1045/1128) | 동 |
| INT8 Cell Accuracy | `0.9202127660` (1038/1128) | 동 |
| FP32→INT8 drop | `0.0062056738` | 동 |
| FP32/INT8 Agreement | `0.9707446809` (1095/1128) | 동 |
| INT8 target mean MAE | `0.4219858156` px | 동 |
| 위치오차 median / p95 | `0.0` px / `8.0` px | `e4_e2_radius1_x1_error_histogram.json` |
| `d` Cell 히스토그램 | `d=0` 1045 · `d=1` 81 · `d=7` **2** | 동 |
| Target TPR (`SCORE_TH=0`) | `0.99822695035461` | `e4_e2_radius1_x1_score_th_calibration.json` |
| No-target FPR (`SCORE_TH=0`) | `0.0` | 동 |
| AUC | `0.999113475177305` | 동 |
| 무표적 599 개 score | min 0 / max **0** / p99 **0** | 동 |

### 17.10.1 이 수치를 읽을 때 반드시 같이 말할 것

- **`d=7` (56 px) 인 표본이 2 개 있다.** 승인서 §2.1 이 `d=1` 최대 5 Frame 지속을
  조건부 수용한 것이지 오차가 없다는 뜻이 아니다.
- **무표적 599 개의 score 가 전부 정확히 `0` 인 것은 CNN 성능이 아니다.**
  Color Gate 가 Blob 을 못 찾으면 Mask 가 전부 0 이 되고 **Tensor 자체가 전부 0** 이 된다.
  전 0 입력 → conv4 전 0 → score 0. `FPR = 0.0000` 은 **전처리가 만든 값**이다.
  Mask 없이 같은 FPR 이 나온다는 근거는 어디에도 없다. → §17.11 · `RUNTIME_COLOR_MASK_BLOCKER.md`
- **외부 Test 540 개는 평가하지 않았고 앞으로도 열지 않는다**
  (`A_TO_B_V06_E4_DEMO_FINAL_APPROVAL_001.md` §4). `model_v04 FINAL` 아님.
- `B_MODEL_HANDOFF.md` §8.2 본문에 **"Held-out AUC는 `0.9991`로 0.5 무작위 수준보다도
  낮다"** 는 문장이 있다. `0.9991` 은 0.5 보다 크므로 **B 생성기 템플릿의 잔재**다.
  **B 소유 문서라 A 가 고치지 않는다.** 인용할 때 이 문장을 그대로 옮기지 마라.

## 17.11 Runtime 블로커 — 정적 시험 PASS ≠ 실시간 시연

**이 모델은 날것의 Event Tensor 로 학습되지 않았다.** Color Frame 에서 만든 파란 표적
Mask 를 곱한 입력으로 학습됐고, 그 Mask 를 만드는 코드가 **A 저장소에 없다.**

```text
grep -rniE "color[_ ]?mask|color_gate|blue|hsv|rgb|radius1" sw/ rtl/ tb/ tools/ sim/
  -> 0 hit  (2026-08-30 실측)

runbook §7.1 이 정한 Live 경로 4 파일 — 전부 없음
  tools/live_demo/camera_sender.py
  tools/live_demo/protocol.py
  sw/live_tracker.c
  sw/live_protocol.h
```

- C 의 하드웨어 Event 경로(`src_x/src_y/src_pol`)에는 **색 정보가 없어서** 원리적으로
  이 Mask 를 만들 수 없다. `INPUT_SRC=1` 로는 이 모델을 못 돌린다.
- 그 Event Source 하드웨어 자체도 아직 없다 (`Event Camera 실제 모델` = **C 미정**,
  공통규격 `:1671`. BD 는 `src_*` 를 상수 0 으로 묶는다).
- 다만 **CR A-004 는 이 경로에 필요 없다.** PC→UART→`npu_load_tensor()` 는
  `INPUT_SRC=0` 을 쓴다. CR A-004 / `WINDOW_SRC=1` 은 **C 승인 전까지 구현 금지** 그대로다.

정본: **`docs/RUNTIME_COLOR_MASK_BLOCKER.md`**

## 17.12 아직 안 끝난 것

| 항목 | 상태 | 막고 있는 것 |
|---|---|---|
| **보드 STEP 1~7 재시험** | **미실시** | 사람이 보드 앞에 앉아야 한다. 새 `.bit` + 새 `.elf` 둘 다 |
| PS CPU INT8/FP32 실측 us | **없다** | 위가 끝나야 나온다. §16 수정본 ELF 로 처음 재는 것이다 |
| `results/board_uart_log.txt` | **없다** — 2026-08-30 에 v01 파일을 `board_uart_log_v01_2026-08-24.txt` 로 보존 이동했다 | 재시험 로그가 이 이름으로 새로 들어온다 |
| B 파트 | **COMPLETE + A 검증 완료** | 없음. ZIP SHA 일치, payload 25/25 DIFF 0 (§17.9.0) |
| **Live Runtime 경로 구현** | **완료** | §18. 호스트 90 check PASS, `live_tracker.elf` `cb23a4d4…` |
| **Live 시험 1~8 (보드·카메라)** | **미실시** | §18.8. 사람이 보드 앞에 앉아야 한다 |
| `event_tensor.py` bit-exact 확인 | **불가** | B `build_v06_dataset.py` 미납품 (§18.3.2) |
| `model_v04 FINAL` | **미승인** | 외부 Test 미평가. `DEMO_ONLY` 유지 |
| C 실물 측정값 | **C 대기** | `A_TO_C_V02_REQUEST_001.md` |
| PS→PL Event Bridge / `WINDOW_SRC=1` | **미착수** | `CHANGE_REQUEST_A_004` **[C 승인 대기]** |

> **보드에서 안 재본 것을 보드 PASS 로 적지 않는다 (§35).**
> 이 §17 은 시뮬·호스트·배치배선까지다. 보드 실측은 한 줄도 안 들어 있다.

---

# §18. Live Runtime 경로 구현 (2026-08-30)

> 운용 절차는 **`docs/LIVE_RUNTIME_GUIDE.md`** 가 정본이다. 여기는 검증 기록이다.
> 원인 분석은 `docs/RUNTIME_COLOR_MASK_BLOCKER.md` (§0.0 에 해소 표시).

## 18.1 무엇을 만들었나

| 파일 | 줄 | 역할 |
|---|---:|---|
| `tools/live_demo/protocol.py` | 155 | Frame 인코딩 / CRC32 / sparse 압축 |
| `tools/live_demo/color_mask.py` | 214 | Mask 생성·적용 (**B 원본 + A 재구성 1 함수**) |
| `tools/live_demo/event_tensor.py` | 135 | Frame 차분 → Tensor, CHW 변환 (**A 재구성**) |
| `tools/live_demo/camera_sender.py` | 298 | PC 송신기 (카메라 / replay / zero / corrupt / ping) |
| `sw/live_protocol.h` | 203 | Frame 규격 + CRC32 (C) |
| `sw/live_tracker.c` | 290 | 보드측 수신·추론 루프 |
| `sw/sim/test_live_protocol.c` | 221 | C↔Python 교차 시험 |
| `tools/live_demo/test_protocol.py` | 177 | 같은 시험 Python 측 |
| `tools/live_demo/test_live_host.sh` | 126 | 호스트 종단 시험 |

합 **1,819 줄** (`wc -l`, 2026-08-30).

같이 고친 것: `sw/Makefile` (`live` / `live-host` 타깃 신설, `arm` 에 `live_tracker.c`
추가, `all` 에 `live` 추가), `sw/build_vitis_unified.py` (`NPU_APP` 로 App 선택).

**RTL·TB 무수정. `npu_test.c` 무수정. Register Map 0 비트 변경.**
`INPUT_SRC=0` + PS-managed START 경로라 **§22 CR 대상이 아니고 CR A-004 와 무관하다.**

## 18.2 계약 확인 — PS 는 Servo/Laser 를 안 건드린다

`rtl/integration/top_system_c.v:329-331` 이 NPU 결과를 RTL 안에서 곧바로 C 제어부에
넣는다.

```verilog
.target_valid(npu_target_valid),
.target_x(npu_target_x), .target_y(npu_target_y),
.target_score(npu_target_score),
```

그래서 `live_tracker.c` 는 Tensor 적재·추론 기동·결과 보고만 한다. Tracking / Servo
PWM / Laser interlock 은 전부 C 소유 RTL 이 한다. **PS 가 개입할 자리가 없다.**

`live_tracker.c` 는 시작할 때 `npu_set_input_src(0)` 과 `npu_set_hw_start_en(0)` 을
명시적으로 부른다 — "Direct START 와 PS START 를 동시에 켜지 마라" 는 C 지시 때문이다.

## 18.3 B 원본 / A 재구성 경계 — 이게 제일 중요하다

B 최종 ZIP 의 `color_masked_event.py` 는 **그대로 import 할 수 없다.**
아래 3 모듈을 부르는데 최종 ZIP 에 없다.

```python
from build_v06_dataset import safe_frame_path
from color_presence_gate import ColorGateConfig, detect_target_presence_detailed, validate_config
from dataset import measure_event_label_alignment, positive_argmax_distance
```

| 구간 | 출처 | 근거 |
|---|---|---|
| `build_mask()` step_1~3 본체 | **B 원본 그대로** | `color_mask.py` |
| `apply_mask()` | **B 원본 그대로** | 동 |
| `hsv_gate_mask()` (HSV inRange + morphology) | **A 재구성** | `detect_target_presence_detailed` 미납품 |
| `build_event_tensor()` (Frame → Tensor) | **A 재구성** | `build_v06_dataset.py` 미납품 |

**재구성 2 건은 bit-exact 증거가 없다.** 문서에 그렇게 적었다 (§35).

### 18.3.1 HSV Gate 재구성의 오차 범위가 좁은 이유

B `build_mask()` 는 `hsv_mask` 를 받은 뒤 findContours → 면적 필터 → 최대 blob →
`drawContours(FILLED)` → resize → dilate 를 **자기가 다시 한다.** 그 부분은 B 원본
코드를 그대로 옮겼다. `detail.present` 도 `build_mask()` 가 `candidates` 로 다시
판정하므로 영향이 없다. 그래서 재구성 오차는 **"HSV `inRange` + morphology
OPEN/CLOSE 결과가 같은가" 하나로 좁혀진다.**

### 18.3.2 Event Tensor 재구성의 근거

공통규격 §7.1 (`64x64x2`, CH0 Positive / CH1 Negative) · §7.4
(`addr = (polarity<<12)|(y<<6)|x`) 에 더해 `case00` 실측을 썼다.

```text
case00  nonzero 43,  값 12~56,  최댓값 56
        CH0 좌표 x 33~36 / y 19~27,  CH1 x 35~38 / y 20~28
```

640x480 을 64x64 로 나누면 칸당 10 x 7.5 픽셀 = 칸 최댓값 75~80.
실측 최댓값 56 이 그 안에 든다 → **칸당 카운트 방식**과 맞는다.
(64x64 로 먼저 축소한 뒤 세는 방식이면 칸 최댓값이 1 이라 안 맞는다.)

**`--diff-threshold` 는 역산이 불가능했다.** 기본 12 는 A 가 고른 값이고 CLI 인자다.

> **Golden 재현이 목적이면 `--replay-hex` 를 쓴다.** 그 경로는 재구성 코드를 아예
> 타지 않고 B 가 준 `input_event.hex` 를 그대로 보낸다. 보드 시험 1 이 그것이다.

## 18.4 호스트 회귀 — **90 check PASS**

```bash
cd sw && make live        # rc=0
```

| 시험 | check | 결과 |
|---|---:|---|
| `test_live_protocol` (C, `-Wall -Wextra -Wpedantic -Werror`) | **34** | PASS |
| `test_protocol.py` (Python) | **41** | PASS |
| `test_live_host.sh` (종단) | **15** | PASS |

C 와 Python 시험파일에 **같은 Frame 바이트열을 박아 놓았다.** 한쪽만 고치면 깨진다.

```text
crc32("123456789") = 0xcbf43926      <- IEEE 802.3 표준 검사값. 양쪽 다 통과
PING  seq=7        = 4e50554c0103070000006f30e9a0
SPARSE seq=0x1234  = 4e50554c010134120b000300000001ff0f7fff1fc82cb9cf4a
```

### 18.4.1 종단 시험이 실제로 확인한 것

`live_tracker.c` 를 mock NPU 로 호스트 빌드해 Python 이 만든 스트림을 흘렸다.

```text
RES seq=1 ... nz=43     case00 sparse
RES seq=2 ... nz=602    case01 sparse
RES seq=3 ... nz=0      case02 (전 0)
RES seq=4 ... nz=43     case00 raw 8192B 강제
ERR crc seq=5           CRC 1 byte 훼손 -> 거부
ERR len=65535           length 훼손 -> 거부
(magic 훼손은 응답 없음 = 조용히 재동기화. 정상)
RES seq=6 ... nz=43     잡음 60 byte 뒤 재동기화 성공
RESET seq=7 / PONG seq=8 ok=0 crc_err=0 bad=0 npu_err=0
```

> **`valid/x/y/score` 는 검사하지 않았다.** `sw/sim/npu_mock.c` 는 `npu_axi.v` 의
> **레지스터 동작** 복제본이지 CNN 이 아니다. 호스트에서는 전부 0 이 나오고 그게
> 정상이다. 추론 정확성은 RTL 48/48 (§17.5) 과 `make cpu` 21 check (§17.6) 가 이미
> 증명했다. 실제 `(36,28,43)` 은 **보드 시험 1** 에서 확인한다.

## 18.5 전처리 실동작 확인 — 합성 파란 표적

`cv2` 가 이 PC 시스템 python 에 없어서 (PEP 668 로 pip 차단) scratchpad venv 에
`opencv-python-headless 5.0.0` 을 넣고 확인했다. **저장소·시스템 python 무변경.**

```text
표적색 HSV = [110 233 230]  -> gate hue 88~118 sat>=120 val>=100  통과
[B build_mask]   radius 0 -> 32 화소,  radius 1 -> 52 화소   (dilate 동작 확인)
[A build_event_tensor]  shape (64,64,2) uint8  nonzero 43  max 80
[B apply_mask]   Mask 밖이 전부 0 : True     nonzero 43 -> 37
                 CHW 8192 byte  Frame 127 byte  sparse  11.0 ms @115200
```

**칸 최댓값 80 이 §18.3.2 의 예측(10 x 8 = 80)과 정확히 맞는다.**

### 18.5.1 무표적 = Tensor 전 0 — FPR `0.0000` 의 정체를 직접 봤다

```text
[무표적] Gate 미검출 mask 화소 = 0
  masking 전 nonzero 4096 -> masking 후 0
```

**표적을 못 찾으면 Tensor 가 통째로 0 이 되고 score 도 0 이 된다.**
§17.10.1 에 적은 경고의 실물 증거다. CNN 이 무표적을 거른 게 아니다.

## 18.6 보드 ELF

```text
results/live_tracker.elf   144,308 byte
  md5     cb23a4d4306c669d428663d4a8356ed7
  sha256  4e23626ed79a0e4c4014e46db6fe619d57105ca45c25f4599ba02a26dfe09b33
  text 28,001 / data 64 / bss 39,312
  같은 소스로 3 회 빌드 md5 3 회 동일 (재현성)
  inbyte(0x00101bc0) / main(0x001009e0) 심볼 확인
```

**`results/npu_test.elf` 는 `833eb0fbadd7e92b8536d161cd604a18` 그대로다** — 빌드 전후
md5 대조 확인. 워크스페이스를 `build/vitis_ws_live_tracker/` 로 갈라 놓아서 서로를
안 지운다.

**`.bit` 은 자체시험과 같은 `npu_soc_cfull.bit` (`b6119c04…`) 을 쓴다.** Live 때문에
비트스트림을 다시 굽지 않았다 — RTL 이 한 줄도 안 바뀌었기 때문이다.

## 18.7 다른 회귀에 영향 없음

```text
make test   76 check PASS      (변화 없음)
make cpu    21 check PASS      (변화 없음)
make arm    PASS               live_tracker.c 가 추가로 들어갔다
make live   90 check PASS      신설
```

RTL 회귀는 안 돌렸다 — `rtl/` `tb/` 에 손대지 않았다.

## 18.8 아직 안 한 것 — **보드/카메라 실측은 한 줄도 없다**

| 항목 | 상태 |
|---|---|
| Live 시험 1 (Golden replay → `36,28,43`) | **미실시** |
| Live 시험 2~3 (zero / 손상 packet) | **미실시** |
| Live 시험 4 (실제 카메라) | **미실시.** Webcam·파란 마커·조명 필요 |
| Live 시험 5~6 (Servo 추적 / 무표적 정지) | **미실시.** C 축 방향 회신 대기 |
| Live 시험 7 (레이저) | **미실시.** KY-008 증빙 없이 켜지 마라 |
| Live 시험 8 (시연 영상) | **미실시** |
| `--diff-threshold` 실측 튜닝 | 시험 4 를 해야 정한다 |
| `event_tensor.py` bit-exact 확인 | B `build_v06_dataset.py` 미납품 |
| `--baud 921600` | 설계만. 보드 BSP 도 같이 바꿔야 하고 미실측 |

> **§35 — 이 §18 에 보드 실측값은 없다.** 145 byte / 12.6 ms 는 호스트에서 잰 Frame
> 크기와 baud 산술이고, 1.258 ms 는 RTL cycle 수다. 보드에서 나온 숫자가 아니다.
