# A — NPU Handoff  (a_npu_v01 / **a_soc_v02**)

> 기준: `TEAM_COMMON_AI_INTEGRATION_SPEC.md` v1.5 §26
> 상태: **NPU Core + AXI4-Lite + Block Design + Bitstream + PS 소프트웨어 완료.**
>       Golden bit-exact 검증 완료. 남은 것은 **보드 실동작(Phase 4)** 과 **C 모듈**.
> 날짜: 2026-08-21 (Phase 3 반영)
>
> 산출물: `results/npu_soc.bit` , `npu_soc.xsa` , **`npu_test.elf`**

---

## 1. NPU Port — `rtl/npu/npu_core.v`

```verilog
module npu_core #(parameter NPE = 8) (
    // ---- Clock / Reset ----
    input  wire        clk,            // 100 MHz
    input  wire        rstn,           // active-low, 동기 해제 권장

    // ---- 제어 ----
    input  wire        start,          // 1 cycle pulse
    output wire        busy,
    output wire        done,           // 1 cycle pulse
    output wire [31:0] cycle_cnt,      // start~done cycle 수

    // ---- A -> C  Target Interface (spec §14) ----
    input  wire signed  [7:0] score_th,      // target_valid 임계값, 기본 0
    output wire        target_valid,
    output wire  [5:0] target_x,             // 4,12,20,28,36,44,52,60
    output wire  [5:0] target_y,
    output wire signed  [7:0] target_score,  // Conv4 Heatmap max, signed INT8

    // ---- C -> A  Event Tensor write (spec §7) ----
    input  wire        ext_we,
    input  wire [12:0] ext_addr,
    input  wire signed  [7:0] ext_data
);
```

## 2. Clock / Reset

```text
CLK        = 100 MHz 단일 클럭 (전 모듈 posedge)
RSTN       = active-low
RESET 규칙 = rstn 해제 후 최소 2 cycle 뒤 start 인가
Timing     = 100 MHz MET (xc7z020clg400-1, 배치배선 후 실측). 상세는 §8
             npu_core 단독 (OOC)      WNS +1.006 / WHS +0.100 / Fmax 111.2 MHz  (08-26)
             top_system (+AXI, OOC)   WNS +0.662 / WHS +0.051                    (08-28)
             A 단독 bitstream         WNS +1.136 / WHS +0.044                    (08-28)
             ** A+C 전 기능 bitstream WNS +0.732 / WHS +0.042 **                 (08-28)
             실제 시스템 클럭 = PS7 FCLK_CLK0 = 100 MHz (clk_fpga_0)
             (npu_core RTL 은 안 바뀌어서 08-26 리포트를 그대로 인용한다:
              results/npu_core_impl_timing.rpt)
```

## 3. Input Tensor 요구사항

```text
Shape           = 64 x 64 x 2   (spec §7.1)
Order           = CHW  (D3 FREEZE REQUEST #001 - 1번)
Address         = (polarity << 12) | (event_y << 6) | event_x
                  polarity 0 = Positive, 1 = Negative
Data            = signed INT8, 실제 유효 범위 0~127 (Event Count saturation)
전송            = ext_we / ext_addr / ext_data, 1 byte per cycle
전송 조건       = busy == 0 일 때만
전송 소요       = 8192 cycle = 82 us @100MHz
```

C 쪽 흐름:

```text
event_window_end pulse
  -> 8192 byte 전송
  -> start pulse
  -> done 대기 (1.258 ms)
  -> target_* 읽기
```

## 4. Output Target Format

```text
target_valid  = (heatmap_max_score > score_th)
target_x[5:0] = heatmap_x * 8 + 4      (spec §14.1)
target_y[5:0] = heatmap_y * 8 + 4
target_score  = signed INT8, Conv4 Heatmap 최대값

유효 시점 = done 펄스 이후, 다음 start 까지 값 유지
좌표계    = 64x64 입력 좌표계, X 좌->우 증가, Y 상->하 증가
가능값    = 4, 12, 20, 28, 36, 44, 52, 60  (8개만)
Dead Zone = C 는 abs(error) <= 4 를 최소 Center/Lock 범위로 사용 (spec §15)
```

## 5. AXI Register

```text
현재 상태: 구현 + 검증 완료.  rtl/integration/npu_axi.v
Base     : 0x4000_0000 , Range 0x1000 (4 KB)
경로     : PS7 M_AXI_GP0 -> AXI SmartConnect -> top_system.s_axi
검증     : tb_npu_axi 120 check PASS / tb_top_system 27 check PASS
           tb_top_system_c 37 check PASS (A+C 통합)
bit field: 공통 지침 v1.5-A1 §20.1  (** C 승인 완료 2026-08-27 **)
Pan/Tilt : 2 헤드. PT#1 카메라 0x20/0x24/0x2C , PT#2 레이저 0x48/0x4C/0x50/0x54
           PT#2 각도는 공통 지침 §15.2 좌표 변환식 필수 (C 담당)
VERSION  : 0x38 을 읽으면 ** 0x4E50_0101 ** 이다 (v0.5).
           0x4E50_0100 이 읽히면 CR A-003 이전 비트스트림이다
근거서   : docs/freeze/D3_FREEZE_REQUEST_A_002.md
           + docs/CHANGE_REQUEST_A_003_c_integration.md (0x58/0x5C, CTRL[5])
```

**2026-08-28 에 늘어난 것 (CR A-003. C 승인 2026-08-27).**
`0x00`~`0x54` 는 **한 비트도 안 바뀌었다.** 뒤에만 붙였다.

**PS 가 반드시 지킬 것 하나:** `STATUS.DONE`(bit0, sticky) 을 폴링해라.
`STATUS.BUSY` 를 폴링하면 START 직후 busy 가 아직 0 이라 오판한다.

전체 Offset 표는 §20.1 을 보고, 여기서는 연결만 적는다:

| Offset | Name | 연결 |
|---:|---|---|
| `0x00` | CTRL | bit0 START(W1P) → `start`, bit1 SOFT_RESET, **bit3 INPUT_SRC**, bit4 IRQ_EN, **bit5 HW_START_EN** |
| `0x04` | STATUS | bit0 `done`(sticky/W1C) / bit1 `busy` / bit2 ERROR(sticky/W1C) / bit3 `target_valid` |
| `0x10` | CYCLE_CNT | `cycle_cnt[31:0]` |
| `0x14` | RESULT_X | `{26'b0, target_x}` |
| `0x18` | RESULT_Y | `{26'b0, target_y}` |
| `0x1C` | RESULT_SCORE | `[7:0] target_score`, `[23:16] score_th` (RW) |
| `0x38` | VERSION | **`0x4E50_0101`** (RO) |
| **`0x58`** | **SERVO_POS_STAT** | **RO.** `{TILT2, PAN2, TILT1, PAN1}` 각 8-bit unsigned. C 가 구동 |
| **`0x5C`** | **CONTROL_STAT** | **RO.** bit 배치는 C 정의. `[31:17] = 0` |

### 5.1 `CTRL[5] HW_START_EN` — START 소유권 (CR A-003 변경 2)

```text
0 = PS-managed (reset 기본값. 예전과 완전히 같다)
    PS 가 INPUT_STAT[1] TENSOR_READY 를 폴링 -> CTRL.START
    ** 지연 예산 : TENSOR_READY 를 본 뒤 한 Event Window(33.333 ms) 안에 써야 한다 **

1 = Direct
    C 의 event_accumulator.tensor_start 가 곧바로 추론을 건다. PS 는 START 를 안 쓴다
    CTRL[3] INPUT_SRC 도 1 이어야 무장된다 (둘 다 봐야 먹는다)
    지연 예산 자체가 없다

** 두 방식을 동시에 켜지 마라 (C 지시). **
무장 중에 PS 가 CTRL.START 를 쓰면 pulse 가 안 나가고 STATUS.ERROR 만 선다.
BUSY 중이나 SOFT_RESET 중에 들어온 hw pulse 도 유실되고 ERROR 로 남는다.
```

C 가 `top_system` 에 줘야 하는 신호가 하나 늘었다: **`hw_start`** (1 cycle pulse).
`c_event_control_top.tensor_start` 를 그대로 연결하면 된다.
통합 top(`top_system_c.v`) 안에서 A 가 이미 배선해 뒀다.

## 6. Version

```text
A_NPU                 = a_npu_v01            npu_core RTL. 한 줄도 안 바뀌었다
A_SOC                 = a_soc_v02            npu_axi + top_system + BD
                                             <- 2026-08-28 CR A-003 반영 (0x58/0x5C, CTRL[5])
A_SOC_C               = a_soc_c_v03          top_system_c (A+C 통합 top)
A_SW                  = a_sw_v05             드라이버 76 check + CPU Baseline 21 check
                                             <- 2026-08-28 STEP 6 SDT Global Timer 수정 (유지)
                                             <- 2026-08-30 생성 헤더 3 종 weight_v04 재생성
PROJECT_SPEC          = common_v1.5-A1
ROLE_SPEC             = role_v1.6
IFC                   = ifc_v0.5             docs/interface_contract.md

Current Model Version = model_v04_demo_masked_radius1_x1
                                             B source commit 487b2a02 (2026-08-30 통합)
                                             DEMO_BLUE_01 / DEMO-MASKED-PASS / DEMO_ONLY
                                             ** model_v04 FINAL 아님. 외부 Test 미평가 **
Weight Version        = weight_v04           weights/*.mem  <- B 실물
Verified Golden       = golden_v04           test_vectors/case{00,01,02}/
Test Vector           = testvec_v04
B Preprocess          = color_masked_event_v02_radius1
                                             PS 전처리 필수. 런타임 코드는 A 미구현
                                             -> docs/RUNTIME_COLOR_MASK_BLOCKER.md
B Part Status         = COMPLETE             B 통보 2026-08-30
                                             Final ZIP b_deliver_v04_demo_masked_radius1_x1_final.zip
                                             SHA 1f3034c16214b087798e945bff2c1ad157be4961
                                                 91524637dc159399e7a4b210
                                             commit 92e5d7d50b03cc73c31adc5639b4920870f1bb5d
                                             ** 전부 B 선언값. A 는 최종 ZIP 파일 미수령 **
                                             A 가 대조한 것은 승인본 ZIP 9fb9559e... 24/24
                                             파일 오면 검증로그 §17.9.1 로 대조. 다르면 즉시 보고
                                             preprocess/color_masked_event.py 는 아직 미수령
C_EVENT / C_CONTROL   = c_event_v04 / c_control_v09   C repo commit 0daa431
```

> **골든은 2026-08-30 에 다시 바뀌었다.** B `model_v04_demo_masked_radius1_x1` 통합.
> 현재 기대값: **`x=36 y=28 score=43 valid=1 cycle=125845`** (case00).
> `model_v03` 의 `score=8` 과 v01 dummy 의 `x=52 y=28 score=127` 은 둘 다 폐기다.
> **`x`/`y`/`cycle` 이 v03 과 같아서 `score` 만 보면 된다.**
>
> **단 이 모델은 `DEMO_ONLY` 다.** `DEMO_BLUE_01` 프로파일 전용이고 외부 Test 540 개는
> 평가하지 않았다 (`external_test_used_for_selection=false`). 무표적 FPR `0.0000` 은
> **PS Color Mask 가 걸려 있을 때의 수치**이지 CNN 단독 성능이 아니다.
> 그 Mask 를 만드는 런타임 코드는 **A 저장소에 아직 없다** —
> `docs/RUNTIME_COLOR_MASK_BLOCKER.md`.
> RTL 이 Python 정수 연산과 bit-exact 하다는 것과는 별개의 문제다.

## 7. Known Limitation

```text
L1. 입력 버퍼가 내부 ping-pong 버퍼를 공유
    -> NPU 추론 중 다음 Window Tensor 를 미리 쓸 수 없다.
    -> 현재 Latency 1.258 ms << Window 5~10 ms 라 MVP 문제 없음.
    -> 필요 시 입력 전용 8KB 버퍼 추가 (BRAM 4개, 현재 사용률 5.71%)

L2. [해소] AXI-Lite / Block Design / Bitstream 완료 (Phase 2).
    남은 것은 보드 실동작 확인뿐이다.

L3. Conv4 는 cout=1 이라 PE 8개 중 1개만 사용
    -> 전체 cycle 의 2.5% 라 무시. 구조 변경 안 함.

L4. Weight / Requant 파라미터는 합성 시 .mem 삽입 방식 (spec §12.1)
    -> Runtime Upload 없음. weight 바뀌면 재합성 필요.

L5. [해소] $readmemh 상대경로 문제. sim/run_bd.tcl 이 fileset verilog_define 으로
    NPU_WEIGHT_DIR 절대경로를 주입한다. xsim 은 기존대로 -d 로 넘긴다.

L6. Sparse / Zero-Skip 미구현 (spec §19 선택 확장)

L7. [해소] 100 MHz Timing 여유 2.7% 문제.
    원인은 Vivado 가 PE 8개의 8x8 곱셈기를 LUT/CARRY4 로 합성한 것이었다.
    npu_pe 에 (* use_dsp = "yes" *) 적용 -> 여유 2.7% -> 7.1%.
    Fallback(PS FCLK 50 MHz, Latency 2.52 ms)은 그대로 남겨 둔다.

L8. [부분 해소] C 실물이 왔다 (c_event_v04 / c_control_v09).
    `run_bd.tcl -tclargs -cfull` 이 top_system_c 로 전부 연결한 비트스트림을 만든다.
    ** 남은 tie 는 src_* 5 종뿐이다 ** — 실제 Event Source 가 PS 소프트웨어라
    PS->PL Event Bridge 가 있어야 풀린다 (CHANGE_REQUEST_A_004 [C 승인 대기]).
    그래서 BD 수치에는 event_adapter 의 Binning 곱셈기가 빠져 있다.
    C 전체 포함 수치는 OOC(results/top_system_c_impl_util.rpt)를 봐라.

L10. PS->PL Event Bridge 미구현. 그래서 WINDOW_SRC 기본값이 승인값 1 이 아니라 0 이다.
    1 로 두면 src_window_end 가 안 와서 Window 가 영영 안 끝난다.
    CHANGE_REQUEST_A_004 승인 후 구현한다.

L9. PS 인터럽트 핸들러 미작성.
    IRQ_F2P 배선과 CTRL.IRQ_EN 은 검증했지만 Vitis 쪽 핸들러는 없다.
    폴링만으로도 충분하다 (Latency 1.26 ms).
```

## 8. Timing / Resource Result

xc7z020clg400-1 (Zybo Z7-20), 100 MHz 제약. **전부 배치배선 후 실측.**

**2026-08-28 재측정 (CR A-003 구현본). 이전 판 수치는 폐기다.**

| 항목 | `npu_core` | `top_system` (+AXI) | **A 단독 (bitstream)** | **A+C 전 기능 (bitstream)** | 전체 |
|---|---:|---:|---:|---:|---:|
| Slice LUT | 573 | 1085 | **1465** (2.75%) | **2324** (4.37%) | 53200 |
| Slice Register | 278 | 851 | **1393** (1.31%) | **2188** (2.06%) | 106400 |
| Block RAM Tile | 8 | 8 | **8** (5.71%) | **12** (8.57%) | 140 |
| DSP48E1 | 12 | 12 | **12** (5.45%) | **18** (8.18%) | 220 |

```text
npu_core 단독 (OOC)       WNS = +0.752 ns , WHS = +0.122 ns
top_system (+AXI, OOC)    WNS = +1.059 ns , WHS = +0.050 ns
top_system_c (+C, OOC)    WNS = +0.197 ns , WHS = +0.106 ns   <- OOC 리셋 fanout 인공물
A 단독 (bitstream)        WNS = +1.203 ns , WHS = +0.044 ns
** A+C 전 기능 (bitstream) WNS = +0.618 ns , WHS = +0.043 ns **  <- 보드용 정식
-> 6 개 타이밍 리포트 전부 "All user specified timing constraints are met."

측정일 2026-08-30 (model_v04_demo 반영본). 08-28 판 수치는 폐기다.
근거   results/bd_*.rpt · npu_core_impl_*.rpt · top_system*_impl_*.rpt
산출물 results/npu_soc.bit / .xsa , results/npu_soc_cfull.bit / .xsa
```

> **OOC 수치와 bitstream 수치를 섞지 마라.** OOC 는 입력에 인공 `set_input_delay 2.000`
> 을 걸어서 `s_axi_aresetn` reset fanout 이 최악 경로가 된다 (논리 1 단, 배선 98.5%).
> **판정은 bitstream 수치로 한다.**
>
> A+C 전 기능에는 9 ns 대 경로가 여럿이라 배치에 따라 1 등이 바뀐다 —
> A 의 Requantizer 덧셈 체인, C 의 Servo PWM 스케일러 등. 둘 다 MET 다.
> v08 시절의 `dual_head_control` runtime-limit 14 단 cone 은 완전히 사라졌고,
> CR A-003 으로 넣은 논리(`hw_start`, 0x58/0x5C read mux)는 리포트에 아예 안 나온다.
> 근거: `results/bd_timing_cfull.rpt` · `docs/PHASE4_VERIFICATION_LOG.md` §15.4.2

> a_npu_v01 초판(Phase 1)은 LUT 1373 / WNS +0.266 ns / Fmax 102.7 MHz 로 보고했다.
> `npu_pe` 에 `use_dsp="yes"` 를 적용해 재측정한 값이 유효하다.
> 2026-08-27 판(A 단독 1441/1392, A+C 2280/2134, WNS +0.842 / +0.548)도 이제 옛것이다.
> 2026-08-28 오전 판(A+C 2326/2187, WNS +0.489)도 마찬가지다. 위 표가 정본이다.

**Latency**

| Layer | 누적 cycle |
|---|---:|
| Conv1 | 35,843 |
| Conv2 | 81,415 |
| Conv3 | 122,635 |
| Conv4 | 125,775 |
| Argmax + 종료 | **125,845** |

```text
125,845 cycle @ 100 MHz = 1.258 ms
```

cycle 수는 데이터에 의존하지 않는 고정 구조라 실제 weight 로 바꿔도 동일하다.

## 9. 검증 결과

| Testbench | 대상 | 결과 |
|---|---|---|
| `tb_npu_requant` | Requantize 3150 case (경계·tie·M 최대값 포함) | PASS, bit-exact |
| `tb_npu_pe` | INT8 MAC 300회 + clr/en | PASS |
| `tb_npu_conv_dense` | Conv1 단독, 8192 byte 전수 비교 | PASS |
| `tb_npu_full` | Conv1/2/3/4 + Argmax 전체 | PASS |

`tb_npu_full` 레이어별 전수 비교:

```text
Conv1  8192 byte  일치
Conv2  4096 byte  일치
Conv3  2048 byte  일치
Conv4    64 byte  일치
Argmax  target=(36,28) score=43 일치       <- model_v04_demo / test_vectors/case00
```

> **`score=8`(model_v03) 과 `(52,28) score=127`(v01 dummy) 은 둘 다 폐기다.**
> 2026-08-30 에 B `model_v04_demo_masked_radius1_x1` 을 통합하면서 다시 바뀌었다.

전체 회귀는 **16 TB × 3 벡터 케이스 = 48/48 PASS** 다
(A 6 종 + C 이식본 9 종 223 check + A/C 통합 `tb_top_system_c` 37 check).

재현:

```bash
./sim/run_sim.sh                                  # case00 (flat)
TV_DIR=../test_vectors/case01/ ./sim/run_sim.sh   # 다른 벡터 셋
cd build && vivado -mode batch -source ../sim/run_synth.tcl
```

## 10. B / C 에게 필요한 것

| # | 상대 | 내용 |
|---|---|---|
| 1 | B | `nn.Conv2d(padding=?)` = 1 확인 |
| 2 | B | 표적 없는 프레임의 Heatmap max score 분포 → `score_th` 확정 |
| 3 | B | 실제 `conv{1..4}_weight_int8.mem`, `requant_M.mem`, layer별 golden hex |
| 4 | C | `ext_we/ext_addr/ext_data` 방식 수용 여부 |
| 5 | B/C | `docs/freeze/D3_FREEZE_REQUEST_A_001.md` 승인 |

---

## 10. PS 소프트웨어 (Phase 3 추가)

```text
sw/npu_regs.h      AXI 레지스터 맵 (이 문서 §5 와 동일 내용)
sw/npu_driver.c    제어 드라이버. Xilinx BSP 의존 없음
sw/npu_test.c      보드 자체시험 STEP 1~7  (배너 a_soc_v02)
sw/cpu_baseline.c  NPU 를 안 쓰는 PS CPU 단독 추론 (STEP 6 비교군)
results/npu_test.elf  Vitis 빌드 결과 (232,960 byte, md5 833eb0fb…)
```

검증: `cd sw && make test` — 호스트 목으로 **76 check PASS** (보드 불필요).
`cd sw && make cpu` — CPU Baseline 정합성 **21 check PASS**.
목(`sw/sim/npu_mock.c`)은 `npu_axi.v` 와 같은 계약을 구현한 것이다.
**RTL 레지스터 동작을 바꾸면 목도 같이 고쳐야 한다.** 안 그러면 거짓 통과한다.

### 보드 도착하면

```text
1. results/npu_soc.bit 프로그램
2. LD0 이 약 1.5 Hz 로 깜빡이는지 확인    <- 안 깜빡이면 bitstream/클럭 문제
3. UART 115200-8-N-1
4. results/npu_test.elf 실행

STEP 1 실패 -> AXI 주소/배선
STEP 3 실패 -> 입력버퍼 write 경로
STEP 4 실패 -> weight .mem 이 bitstream 에 제대로 구워졌는지
```

### C 에게

`rtl/integration/c_module_stub.v` 는 **A 가 만든 자리표시자**다.
포트 골격이 이미 맞춰져 있으니 안을 채우면 된다.
자리표시자 포함 통합 측정 결과 **100 MHz 가 유지된다** (WNS +1.121 ns).
