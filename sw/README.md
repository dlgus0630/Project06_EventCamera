# PS 소프트웨어 (A 파트)

NPU 를 PS(ARM Cortex-A9)에서 제어하는 bare-metal 코드.

```text
npu_regs.h        AXI 레지스터 맵. rtl/integration/npu_axi.v 와 1:1 대응
npu_driver.h/.c   제어 드라이버. Xilinx BSP 의존 없음 (순수 C99)
npu_test.c        보드 자체시험 프로그램 (STEP 1~7)
test_tensor.h     자동 생성. tools/gen_test_tensor_c.py 가 만든다
int8_weights.h    자동 생성. tools/gen_int8_weights_c.py    (CPU INT8 Baseline)
fp32_weights.h    자동 생성. tools/dump_fp32_weights.py     (CPU FP32 Baseline)
                  ** 셋 다 weights/ 와 test_vectors/ 를 갈아끼우면 반드시 다시 만든다 **
build_vitis.tcl        XSA -> ELF   (classic Vitis IDE 가 설치된 PC 용)
build_vitis_unified.py XSA -> ELF   (통합 Vitis 전용. classic 없어도 된다)

sim/npu_mock.c    npu_axi.v 동작을 복제한 호스트 목
sim/test_driver.c 드라이버 단위시험 (보드 불필요)

live_tracker.c        ** Live 시연 전용 보드 프로그램. npu_test.elf 를 대체하지 않는다 **
live_protocol.h       PC <-> 보드 Frame 규격 + CRC32. tools/live_demo/protocol.py 와 한 쌍
sim/test_live_protocol.c  위 규격의 C 측 시험 (Python 측과 같은 바이트열을 박아 놨다)
```

> **ELF 가 두 개다. 섞지 마라.**
>
> | ELF | 언제 | 문서 |
> |---|---|---|
> | `results/npu_test.elf` `833eb0fb…` | 보드 자체시험 STEP 1~7 | `docs/PHASE4_BOARD_TEST_GUIDE.md` §12.0 |
> | `results/live_tracker.elf` `cb23a4d4…` | 실시간 시연 | `docs/LIVE_RUNTIME_GUIDE.md` |
>
> **`.bit` 은 둘 다 같은 `npu_soc_cfull.bit` (`b6119c04…`) 을 쓴다.**

## 왜 드라이버가 Xilinx 헤더에 의존하지 않나

`npu_io_read32` / `npu_io_write32` 두 함수로만 하드웨어를 만진다.
그래서 같은 `npu_driver.c` 를

- 보드에서는 실제 MMIO 로
- 호스트에서는 `sim/npu_mock.c` 로

돌릴 수 있다. **보드 없이 드라이버 로직을 검증**하려고 이렇게 짰다.

## 실행

```bash
# 호스트 단위시험 (보드 불필요)
cd sw && make test        # 드라이버 76 check
cd sw && make cpu         # PS CPU Baseline 21 check
cd sw && make live        # Live 전송 규격 90 check (C 34 + Python 41 + 종단 15)
cd sw && make all         # 위 셋 전부

# ARM 크로스컴파일 확인 (live_tracker.c 도 포함된다)
cd sw && make arm

# 테스트 벡터/weight 헤더 재생성 (B 새 weight 오면 — 순서 지켜라)
python3 tools/pack_weights.py
python3 tools/gen_requant_tv.py
python3 tools/gen_test_tensor_c.py test_vectors/case00
python3 tools/gen_int8_weights_c.py
python3 tools/dump_fp32_weights.py

# Vitis 빌드 (보드용 ELF) — 설치된 Vitis 종류에 따라 하나만
source <VITIS>/2024.2/settings64.sh   # PC 마다 다름. 본인 설치 경로

vitis -s sw/build_vitis_unified.py    # 통합(Unified) Vitis -> npu_test.elf
cd build && xsct ../sw/build_vitis.tcl   # classic Vitis IDE 가 있는 PC

# Live 시연용 ELF (통합 Vitis 만 지원). npu_test.elf 는 안 건드린다
NPU_APP=live_tracker vitis -s sw/build_vitis_unified.py   # -> results/live_tracker.elf
```

`NPU_APP` 는 워크스페이스도 `build/vitis_ws_live_tracker/` 로 가른다.
하나를 구워도 다른 하나가 안 지워진다.

Vivado GUI 프로젝트에서 새 XSA를 만들었다면 기본 `results/npu_soc.xsa`를
덮어쓰지 말고 입력만 선택할 수 있다. 두 Vitis 경로 모두 같은 환경변수를 받는다.

```bash
NPU_XSA="$PWD/NPU_Pr_vivado/export/NPU_Pr_vivado.xsa" \
  vitis -s sw/build_vitis_unified.py
```

`xsct` 쪽이 아래로 죽으면 그 PC 에는 classic IDE 가 없는 것이다. unified 쪽을 써라.

```text
Error: --classic option is only supported by full Vitis installation.
Timeout while establishing a connection with Vitis
```

두 스크립트는 같은 XSA / 같은 소스 / 같은 산출물(`results/npu_test.elf`) 을 쓴다.
차이는 하나뿐이다: 통합 Vitis 는 **SDT** 기반이라 `xparameters.h` 에
`XPAR_FABRIC_NPU_0_IRQ_INTR` 이 없어서 `npu_test.c` 의 IRQ 번호 컴파일 검사가
조용히 건너뛴다. `XPAR_NPU_0_BASEADDR` 검사는 양쪽 다 동작한다.

## 보드 도착하면 하는 순서

> **자세한 절차·동작별 확인표·실패 진단표는 `docs/PHASE4_BOARD_TEST_GUIDE.md`.**
> 여기는 요약만 둔다.

```text
1. Vivado Hardware Manager 로 비트스트림 프로그램
     A 단독      results/npu_soc.bit
     전 기능     results/npu_soc_cfull.bit   <- A+C 통합 시험은 이쪽
2. LD0 이 약 1.5 Hz 로 깜빡이는지 눈으로 확인   <- 안 깜빡이면 bitstream/클럭 문제
3. UART 115200-8-N-1 열기   (Zybo 는 PS UART1, /dev/ttyUSB1 쪽)
4. npu_test.elf 실행

STEP 1 실패 -> AXI 주소/배선 (LD0 은 깜빡이는데 VERSION 이 안 읽힘)
               또는 ** 옛 비트스트림 + 새 ELF ** (VERSION 이 0x4e500100 으로 읽힌다)
STEP 3 실패 -> 입력버퍼 write 경로
STEP 4 실패 -> RTL 은 맞는데 실물이 다름. weight .mem 이 bitstream 에 제대로
               구워졌는지 확인 (합성 시 $readmemh 경로)

STEP 1 기대값: VERSION = 0x4e500101   (** 0x4e500100 은 CR A-003 이전 판이다 **)
STEP 4 기대값: valid=1  x=36  y=28  score=43 cycle=125845 (1.258 ms)
               model_v04_demo_masked_radius1_x1 / test_vectors/case00 기준.
               ** score=8 은 model_v03, x=52 score=127 은 v01 dummy. 둘 다 폐기 **
               ** x/y/cycle 은 v03 과 같고 score 만 8 -> 43 이다. 놓치기 쉽다 **
STEP 4 직후 LD2(target_valid) 가 켜진 채로 유지된다. 눈으로 보이는 증거다.
STEP 7 이 0x58/0x5C 를 읽어 지금 올라간 게 A 단독인지 전 기능인지 알려준다.
```

**`.bit` 을 새로 구웠으면 `.elf` 도 같이 구워라.** 2026-08-28 에 `VERSION` 이
`0x4E50_0101` 로 올라가서 옛 조합은 STEP 1 에서 멈춘다 (의도한 동작이다).

## PS 가 반드시 지킬 것

```text
STATUS.DONE(bit0, sticky) 를 폴링해라. STATUS.BUSY 를 폴링하지 마라.
  - done 은 RTL 에서 1 cycle 펄스라 AXI 폴링으로 절대 못 잡는다.
    그래서 DONE 을 sticky 로 만들었다.
  - START 직후에는 busy 가 아직 0 이다 (레지스터 1 cycle 지연).
    BUSY 를 폴링하면 "시작하자마자 끝났다"로 오판한다.
```

드라이버의 `npu_wait_done()` 이 이걸 지키고 있고,
`sim/test_driver.c` §4 가 그 동작을 검증한다.


## Direct START — `CTRL[5] HW_START_EN` (2026-08-28 신설)

C 하드웨어 경로(`INPUT_SRC=1`)에서 START 를 누가 거는지 고른다.

```c
npu_set_input_src(1);          /* C 의 Event Accumulator 가 Tensor 를 채운다 */

/* (a) PS-managed — reset 기본값. 예전과 완전히 같다 */
npu_run_hw_frame(POLL_LIMIT, &r);   /* TENSOR_READY 대기 -> START -> DONE -> 결과 */

/* (b) Direct — PS 가 START 경로에서 빠진다 */
npu_set_hw_start_en(1);             /* INPUT_SRC 도 1 이어야 무장된다 */
npu_wait_done(POLL_LIMIT);          /* 하드웨어가 알아서 START 한다 */
npu_get_result(&r);
```

**두 방식을 동시에 켜지 마라.** C 지시이고 RTL 이 강제한다 — 무장 중에 PS 가
`CTRL.START` 를 쓰면 pulse 가 안 나가고 `STATUS.ERROR` 만 선다.
**같은 cycle 에 겹쳐도 배타적이다** — 인수인계 write(`START|INPUT_SRC`) 와
`tensor_start` 가 정확히 같은 cycle 에 와도 pulse 는 한 쪽만 나가고
진 쪽은 `STATUS.ERROR` 로 남는다 (`PHASE4_VERIFICATION_LOG.md` §15.2.1.1).
드라이버는 그 전에 막는다: 무장 중 `npu_start()` / `npu_run_hw_frame()` 은
`NPU_ERR_ARG` 를 돌려준다.

| | PS-managed | Direct |
|---|---|---|
| `CTRL[5]` | 0 (기본값) | 1 |
| PS 지연 예산 | TENSOR_READY 를 본 뒤 **한 Window(33.333 ms) 안에** START | **없음** |
| PS 가 하는 일 | 폴링 + START + DONE | DONE 만 |

## 상태 RO — `0x58` / `0x5C` (2026-08-28 신설)

C 가 구동하고 PS 가 읽는다. A 단독 비트스트림에서는 둘 다 0 이다 (C 논리가 없다).

```c
npu_servo_pos_t sp;
npu_get_servo_pos(&sp);        /* 0x58. pan1/tilt1 = 카메라, pan2/tilt2 = 레이저 */

uint32_t cs = npu_control_stat();          /* 0x5C */
if (cs & NPU_CST_LASER_EN)   { /* 광원 ON. 시험 중이면 즉시 전원 차단 */ }
if (cs & NPU_CST_LIMIT_FAULT){ /* SAFE_LIMIT 값이 거부됐다 */ }

uint32_t is = npu_input_stat();            /* 0x0C */
unsigned evt = NPU_IS_EVT_CNT(is), drop = NPU_IS_DROP_CNT(is);
```

bit 이름은 전부 `sw/npu_regs.h` 의 `NPU_CST_*` / `NPU_SPS_*` / `NPU_IS_*` 다.
의미는 C 가 정의했다 (`rtl/control/c_event_control_top.v` 머리주석).

> `sw/sim/npu_mock.c` 는 `rtl/integration/npu_axi.v` 의 동작 복제본이다.
> **RTL 레지스터 동작을 바꾸면 목도 같이 고쳐라.** 안 그러면 76 check 가
> 옛 계약을 검사하며 거짓 통과한다.
