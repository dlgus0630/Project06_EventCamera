# PS 소프트웨어 (A 파트)

NPU를 PS(ARM Cortex-A9)에서 제어하는 bare-metal 코드입니다.

```text
npu_regs.h        AXI 레지스터 맵. rtl/integration/npu_axi.v 와 1:1 대응
npu_driver.h/.c   제어 드라이버. Xilinx BSP 의존 없음 (순수 C99)
npu_test.c        보드 자체시험 프로그램 (STEP 1~7)
test_tensor.h     자동 생성. tools/gen_test_tensor_c.py에서 생성합니다.
int8_weights.h    자동 생성. tools/gen_int8_weights_c.py    (CPU INT8 Baseline)
fp32_weights.h    자동 생성. tools/dump_fp32_weights.py     (CPU FP32 Baseline)
                  ** weights/와 test_vectors/를 교체하면 세 헤더를 모두 다시 생성합니다. **
build_vitis.tcl        XSA -> ELF   (classic Vitis IDE 가 설치된 PC 용)
build_vitis_unified.py XSA -> ELF   (통합 Vitis에서 실행합니다.)

sim/npu_mock.c    npu_axi.v 동작을 복제한 호스트 목
sim/test_driver.c 드라이버 단위시험 (보드 불필요)

live_tracker.c        ** Live 시연 전용 보드 프로그램. npu_test.elf를 별도로 사용합니다. **
live_protocol.h       PC <-> 보드 Frame 규격 + CRC32. tools/live_demo/protocol.py 와 한 쌍
sim/test_live_protocol.c  위 규격의 C 측 시험 (Python 측과 같은 바이트열을 사용합니다.)
```

> **ELF 두 개는 아래 표의 용도에 맞게 사용합니다.**
>
> | ELF | 언제 | 문서 |
> |---|---|---|
> | `results/npu_test.elf` `833eb0fb…` | 보드 자체시험 STEP 1~7 | `docs/PHASE4_BOARD_TEST_GUIDE.md` §12.0 |
> | `results/live_tracker.elf` `cb23a4d4…` | 실시간 시연 | `docs/LIVE_RUNTIME_GUIDE.md` |
>
> **`.bit` 은 둘 다 같은 `npu_soc_cfull.bit` (`b6119c04…`) 을 씁니다.**

## 드라이버가 Xilinx 헤더에 의존하지 않는 이유

`npu_io_read32` / `npu_io_write32` 두 함수로만 하드웨어에 접근합니다.
그래서 같은 `npu_driver.c` 를

- 보드에서는 실제 MMIO 로
- 호스트에서는 `sim/npu_mock.c` 로

실행할 수 있습니다. 이 구조로 **보드 없이 드라이버 로직을 검증**할 수 있습니다.

## 실행

```bash
# 호스트 단위시험 (보드 불필요)
cd sw && make test        # 드라이버 76 check
cd sw && make cpu         # PS CPU Baseline 21 check
cd sw && make live        # Live 전송 규격 90 check (C 34 + Python 41 + 종단 15)
cd sw && make all         # 위 셋 전부

# ARM 크로스컴파일 확인 (live_tracker.c도 포함합니다.)
cd sw && make arm

# 테스트 벡터/weight 헤더 재생성 (B의 새 weight를 받으면 아래 순서대로 실행합니다.)
python3 tools/pack_weights.py
python3 tools/gen_requant_tv.py
python3 tools/gen_test_tensor_c.py test_vectors/case00
python3 tools/gen_int8_weights_c.py
python3 tools/dump_fp32_weights.py

# Vitis 빌드 (보드용 ELF) — 설치된 Vitis 종류에 따라 하나만
source <VITIS>/2024.2/settings64.sh   # PC 마다 다름. 본인 설치 경로

vitis -s sw/build_vitis_unified.py    # 통합(Unified) Vitis -> npu_test.elf
cd build && xsct ../sw/build_vitis.tcl   # classic Vitis IDE 가 있는 PC

# Live 시연용 ELF (통합 Vitis 만 지원). npu_test.elf는 별도 산출물로 유지합니다.
NPU_APP=live_tracker vitis -s sw/build_vitis_unified.py   # -> results/live_tracker.elf
```

`NPU_APP` 는 별도 워크스페이스 `build/vitis_ws_live_tracker/`를 사용합니다.
각 ELF는 별도 경로에 생성됩니다.

Vivado GUI 프로젝트에서 새 XSA를 만들었다면 기본 `results/npu_soc.xsa`를
덮어쓰지 말고 입력만 선택할 수 있습니다. 두 Vitis 경로 모두 같은 환경변수를 받습니다.

```bash
NPU_XSA="$PWD/NPU_Pr_vivado/export/NPU_Pr_vivado.xsa" \
  vitis -s sw/build_vitis_unified.py
```

`xsct`에서 아래 오류가 출력되면 통합 Vitis 빌드 명령을 사용합니다.

```text
Error: --classic option is only supported by full Vitis installation.
Timeout while establishing a connection with Vitis
```

두 스크립트는 같은 XSA / 같은 소스 / 같은 산출물(`results/npu_test.elf`) 을 씁니다.
통합 Vitis는 **SDT** 기반이라 `xparameters.h`에
`XPAR_FABRIC_NPU_0_IRQ_INTR` 이 없어서 `npu_test.c` 의 IRQ 번호 컴파일 검사가
생략됩니다. `XPAR_NPU_0_BASEADDR` 검사는 양쪽 다 동작합니다.

## 보드 실행 순서

> **자세한 절차·동작별 확인표·실패 진단표는 `docs/PHASE4_BOARD_TEST_GUIDE.md`에 있습니다.**
> 여기는 요약만 둡니다.

```text
1. Vivado Hardware Manager 로 비트스트림 프로그램
     A 단독      results/npu_soc.bit
     전 기능     results/npu_soc_cfull.bit   <- A+C 통합 시험은 이쪽
2. LD0 이 약 1.5 Hz 로 깜빡이는지 눈으로 확인   <- 안 깜빡이면 bitstream/클럭 문제
3. UART 115200-8-N-1 열기   (Zybo 는 PS UART1, /dev/ttyUSB1 쪽)
4. npu_test.elf 실행

STEP 1 실패 -> AXI 주소/배선 (LD0 은 깜빡이는데 VERSION 이 안 읽힘)
               또는 ** 옛 비트스트림 + 새 ELF ** (VERSION이 0x4e500100으로 읽힙니다.)
STEP 3 실패 -> 입력버퍼 write 경로
STEP 4 실패 -> RTL 은 맞는데 실물이 다름. weight .mem 이 bitstream 에 제대로
               구워졌는지 확인 (합성 시 $readmemh 경로)

STEP 1 기대값: VERSION = 0x4e500101   (** 0x4e500100은 CR A-003 이전 버전입니다. **)
STEP 4 기대값: valid=1  x=36  y=28  score=43 cycle=125845 (1.258 ms)
               model_v04_demo_masked_radius1_x1 / test_vectors/case00 기준.
               ** score=8 은 model_v03, x=52 score=127 은 v01 dummy. 둘 다 폐기 **
               ** x/y/cycle 은 v03 과 같고 score만 8 -> 43으로 바뀌었습니다. **
STEP 4 직후 LD2(target_valid)가 계속 켜져 있어 유효한 결과를 확인할 수 있습니다.
STEP 7 이 0x58/0x5C 를 읽어 지금 올라간 게 A 단독인지 전 기능인지 알려줍니다.
```

**`.bit`을 새로 빌드했다면 `.elf`도 함께 빌드합니다.** 2026-08-28 에 `VERSION` 이
`0x4E50_0101` 로 올라가서 옛 조합은 의도대로 STEP 1에서 멈춥니다.

## PS 가 반드시 지킬 것

```text
STATUS.DONE(bit0, sticky)을 폴링합니다.
  - done 은 RTL 에서 1 cycle 펄스라 AXI 폴링에서 놓칠 수 있습니다.
    그래서 DONE 을 sticky 로 만들었습니다.
  - 레지스터가 1 cycle 늦게 갱신되므로 START 직후에는 busy가 0입니다.
    BUSY 를 폴링하면 시작 직후를 완료로 잘못 판단할 수 있습니다.
```

드라이버의 `npu_wait_done()`은 이 완료 조건을 따르며,
`sim/test_driver.c` §4 가 그 동작을 검증합니다.


## Direct START — `CTRL[5] HW_START_EN` (2026-08-28 신설)

C 하드웨어 경로(`INPUT_SRC=1`)에서 START 를 누가 거는지 고릅니다.

```c
npu_set_input_src(1);          /* C의 Event Accumulator가 Tensor를 채웁니다. */

/* (a) PS-managed — reset 기본값입니다. */
npu_run_hw_frame(POLL_LIMIT, &r);   /* TENSOR_READY 대기 -> START -> DONE -> 결과 */

/* (b) Direct — 하드웨어가 START를 구동합니다. */
npu_set_hw_start_en(1);             /* INPUT_SRC도 1이어야 무장됩니다. */
npu_wait_done(POLL_LIMIT);          /* 하드웨어가 START를 인가합니다. */
npu_get_result(&r);
```

**한 번에 한 가지 START 방식을 사용합니다.** C 파트에서 정의한 제약을 RTL에서 강제합니다. 무장 중에 PS가
`CTRL.START` 를 쓰면 `STATUS.ERROR`만 설정됩니다.
**같은 cycle에도 START 요청 한쪽만 수락합니다.** 인수인계 write(`START|INPUT_SRC`)와
`tensor_start` 가 정확히 같은 cycle 에 와도 pulse 는 한 쪽만 나가고
거부된 쪽은 `STATUS.ERROR`로 기록됩니다 (`PHASE4_VERIFICATION_LOG.md` §15.2.1.1).
드라이버도 이 조건을 점검합니다. 무장 중 `npu_start()` / `npu_run_hw_frame()` 은
`NPU_ERR_ARG` 를 돌려줍니다.

| | PS-managed | Direct |
|---|---|---|
| `CTRL[5]` | 0 (기본값) | 1 |
| PS 지연 예산 | TENSOR_READY 를 본 뒤 **한 Window(33.333 ms) 안에** START | **없음** |
| PS 가 하는 일 | 폴링 + START + DONE | DONE 만 |

## 상태 RO — `0x58` / `0x5C` (2026-08-28 신설)

C 가 구동하고 PS 가 읽습니다. A 단독 비트스트림에서는 두 값이 모두 0입니다. C 통합 비트스트림에서는 해당 상태를 읽을 수 있습니다.

```c
npu_servo_pos_t sp;
npu_get_servo_pos(&sp);        /* 0x58. pan1/tilt1 = 카메라, pan2/tilt2 = 레이저 */

uint32_t cs = npu_control_stat();          /* 0x5C */
if (cs & NPU_CST_LASER_EN)   { /* 광원 ON. 시험 중이면 즉시 전원 차단 */ }
if (cs & NPU_CST_LIMIT_FAULT){ /* SAFE_LIMIT 값이 거부됐습니다. */ }

uint32_t is = npu_input_stat();            /* 0x0C */
unsigned evt = NPU_IS_EVT_CNT(is), drop = NPU_IS_DROP_CNT(is);
```

bit 이름은 전부 `sw/npu_regs.h` 의 `NPU_CST_*` / `NPU_SPS_*` / `NPU_IS_*`입니다.
C 파트가 각 bit의 의미를 정의했습니다 (`rtl/control/c_event_control_top.v` 머리 주석).

> `sw/sim/npu_mock.c` 는 `rtl/integration/npu_axi.v` 의 동작 복제본입니다.
> **RTL 레지스터 동작을 변경하면 호스트 목도 함께 갱신합니다.** 이렇게 해야 76개 검사가 현재 계약을 검증합니다.
