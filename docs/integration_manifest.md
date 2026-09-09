# integration_manifest — 통합 전에 버전이 맞는지 보는 표

> **근거:** 공통 지침 §27 · **소유:** A · **갱신:** 2026-08-30 (B `model_v04_demo` 후보 통합 + 전량 재빌드)
>
> **규칙:** 이 표의 버전이 서로 안 맞으면 통합 Debug 를 시작하지 않는다.
> B/C 산출물이 도착하면 **먼저 여기를 고치고** 그 다음에 파일을 교체한다.

---

## 1. 현재 버전 (§27 형식)

```text
PROJECT_SPEC     = common_v1.5-A1       docs/TEAM_COMMON_AI_INTEGRATION_SPEC.md
                 <- 본문은 v1.5 그대로. §20.1 에 0x58/0x5C + CTRL[5] 만 뒤에 추가한 부속개정
ROLE_SPEC        = role_v1.6            docs/TEAM_ROLE_PLAN.md
PLAN_SPEC        = plan_v1.4            docs/NPU_DEVELOPMENT_PLAN.md
INTERFACE        = ifc_v0.5             docs/interface_contract.md
                 <- C 기준과 일치. CHANGE_REQUEST_A_003 [C 승인 2026-08-27 -> A 구현 2026-08-28]
                    남은 차이는 WINDOW_SRC 뿐이고 그건 CHANGE_REQUEST_A_004 [C 승인 대기]

MODEL            = model_v04_demo_masked_radius1_x1
                 <- B source commit 487b2a02dcbfb77fb77a6b591b0d20215f1ae3fa (2026-08-30 통합)
                    DEMO_BLUE_01 / DEMO-MASKED-PASS / scope DEMO_ONLY
                    ** model_v04 FINAL 아님. 외부 Test 540 미평가 **
WEIGHT           = weight_v04           weights/*.mem  <- B 실물
GOLDEN           = golden_v04           test_vectors/case{00,01,02}/
TESTVEC          = testvec_v04          3 케이스 x 6 파일
B_PREPROCESS     = color_masked_event_v02_radius1
                 <- PS 전처리 필수. 런타임 구현은 A 미착수 (RUNTIME_COLOR_MASK_BLOCKER.md)
B_EXTERNAL_TEST  = temporal_v03_001     540 연속 프레임, training_allowed=false. 열지 않는다
B_STATUS         = COMPLETE              수령·A 검증 완료 2026-08-30
                 <- Final ZIP  b_deliver_v04_demo_masked_radius1_x1_final.zip  77374 B
                    ZIP SHA    1f3034c16214b087798e945bff2c1ad157be496191524637dc159399e7a4b210
                               ** A 재계산 일치. sidecar 도 일치 **
                    unzip -t   No errors detected
                    manifest   34/34 OK, 0 FAILED
                    payload    A 통합본과 cmp 바이트 비교 25/25, DIFF 0
                    b_repo_commit 1d4421b394e7d675a784ecebd246af718024e142  (payload 커밋)
                    ZIP 기록 커밋 92e5d7d50b03cc73c31adc5639b4920870f1bb5d  (B 통보. 패키지 밖)
                    A 재빌드   불필요 (payload 동일. 사용자 판정)
                    근거: PHASE4_VERIFICATION_LOG.md §17.9.0
                    수령 위치: b_approval_v06_e4_radius1/final/ (.gitignore §12)
B_PREPROCESS_SRC = preprocess/color_masked_event.py   ** 수령 완료 **
                 <- c02d6993ce7ed92e1a8c86ecdb1cf60c6518780a6a66dd250af97efd0857f0f2
                    config f6533bc7a8fe97e915ddd8dab7ff397086501a248eb142728c708ab222e47036
                    tools/live_demo/ 로 사본 배치. 검증로그 §17.9.2
                 ** 단 build_v06_dataset.py / color_presence_gate.py 는 안 왔다.
                    그 두 곳만 A 재구성이다. 검증로그 §18.3 **

새 골든 (case00) : x=36 y=28 score=43 valid=1 cycle=125845
                   ** model_v03 의 score=8 은 폐기. x/y/cycle 은 같다 **

A_NPU            = a_npu_v01            RTL TB PASS. npu_core 는 한 줄도 안 바뀌었다
A_SOC            = a_soc_v02            npu_axi + top_system + BD
                 <- CR A-003: 0x58/0x5C RO + CTRL[5] HW_START_EN. VERSION 0x4E50_0101
A_SOC_C          = a_soc_c_v03          top_system_c = top_system + C 실물 + SW1/SW3 2FF
                 <- tensor_start -> u_a.hw_start, 상태 2종 -> u_a 의 0x58/0x5C
A_SW             = a_sw_v05             PS 드라이버 76 check + CPU Baseline 21 check PASS
                 <- npu_test.c 는 무수정. test_tensor.h / int8_weights.h /
                    fp32_weights.h 가 weight_v04 로 재생성됐다 (검증로그 §17.3)
                    STEP 6 SDT Global Timer 수정(§16)은 새 ELF 에도 유지 확인 (§17.8.1)

C_EVENT          = c_event_v04          C repo commit 0daa431 (2026-08-27 2차 갱신)
C_CONTROL        = c_control_v09        dual_head_control.v 1개만 교체. 나머지 7종 md5 동일
                 <- c_module_stub.v(A 자리표시자)는 -stub 빌드 전용으로만 남긴다

BITSTREAM        = build_v04_a_only     results/npu_soc.bit                 MET
                   build_v06_cfull      results/npu_soc_cfull.bit           ** MET. 보드용 정식 **
                   build_v06_cfull_nrt  results/npu_soc_cfull_nortlim.bit   MET. 디버그 전용
BOARD_VERIFIED   = a_soc_v01 @ 2026-08-24  <- v01 dummy 기준. **폐기. 재시험 필요**
                 <- 2026-08-28 1 차 시험은 STEP 6 tick 0 으로 FAIL (검증로그 §16)
                 <- 이제 새 cfull.bit + 새 ELF 짝으로 다시 받아야 한다
A_LIVE           = a_live_v01          Live Runtime 경로. 호스트 90 check PASS
                 <- tools/live_demo/{camera_sender,protocol,color_mask,event_tensor}.py
                    sw/{live_tracker.c,live_protocol.h}
                    results/live_tracker.elf   cb23a4d4306c669d428663d4a8356ed7
                    INPUT_SRC=0 + PS-managed START. Register Map 0 비트 변경
                    운용: docs/LIVE_RUNTIME_GUIDE.md   검증: 동 §18
                    ** 보드/카메라 실측은 한 줄도 없다 (§18.8) **
A_PENDING        = ps_pl_event_bridge   CHANGE_REQUEST_A_004 [C 승인 대기]. WINDOW_SRC=1 도 여기 묶임
                   live_board_test      Live 시험 1~8 미실시. 사람 + 카메라 + 서보 필요
                   event_tensor_exact   A 재구성이라 B 원본과 bit-exact 확정 불가
```

---

## 2. 산출물 지문

### 2.0 A 단독 (**2026-08-30 재빌드 — B `model_v04_demo` 후보 반영**)

| 파일 | 크기 | md5 | 만든 명령 |
|---|---:|---|---|
| `results/npu_soc.bit` | 4,045,674 | `a54587d681877b1e52ebb81f916f79a3` | `run_bd.tcl` |
| `results/npu_soc.xsa` | 424,652 | `f4dff11507d3be21741b4a4f6ab10006` | `run_bd.tcl` |
| `results/npu_test.elf` | 232,960 | `833eb0fbadd7e92b8536d161cd604a18` | `build_vitis_unified.py` |

### 2.0.1 C 실물 통합 — **B `model_v04_demo` 반영 재빌드 (2026-08-30)**

| 파일 | 크기 | md5 | 만든 명령 | 보드 |
|---|---:|---|---|---|
| `results/npu_soc_cfull.bit` | 4,045,674 | `b6119c0402d77d615e59cc3333b03c7a` | `run_bd.tcl -tclargs -cfull` | **정식 (WNS +0.618 MET)** |
| `results/npu_soc_cfull.xsa` | 460,714 | `5b62fa40100f356b5938270187360c4a` | 〃 | 〃 |
| `results/npu_soc_cfull_nortlim.bit` | 4,045,674 | `f83ac915f9df525ac26707bf5e689a5e` | `run_bd.tcl -tclargs -cfull -nortlim` | 디버그 전용 (WNS +0.929 MET) |
| `results/npu_soc_cfull_nortlim.xsa` | 453,838 | `e19ae7d1e69dcdb3a797aff4c6bc044e` | 〃 | 〃 |

> **폐기된 지문 목록 — 이 값이 보이면 낡은 파일이다.**
>
> | 시점 | `npu_soc.bit` | `npu_soc_cfull.bit` | `npu_test.elf` |
> |---|---|---|---|
> | `c_control_v08` | — | `d010eb3a…` **VIOLATED** | — |
> | `c_control_v09` (08-27) | `e0e008ca…` | `0c65413f…` | `4854670d…` |
> | CR A-003 오전 판 (08-28) | `a0ff6f0d…` | `a2849669…` | `6e03dba1…` |
> | CR A-003 최종 (08-28 12:35) | `a4b3c510…` | `7209bd3f…` | `1776134b…` **STEP 6 타이머 FAIL 판** |
> | STEP 6 타이머 수정 (08-28 16:xx) | `a4b3c510…` | `7209bd3f…` | `2e19eb01…` |
> | **`model_v04_demo` (08-30 01:4x)** | **`a54587d6…`** | **`b6119c04…`** | **`833eb0fb…`** |
>
> **08-28 16:xx 줄은 `.elf` 만 바뀌었다.** STEP 6 수정 범위가 `sw/npu_test.c` 하나라
> `.bit`/`.xsa` 는 12:3x 판 그대로였다. 근거: `PHASE4_VERIFICATION_LOG.md` §16
>
> **08-30 줄은 셋 다 바뀌었다.** weight 가 BRAM INIT 로 비트스트림에 들어가고
> 기대값이 `test_tensor.h` 로 ELF 에 들어가기 때문이다. `VERSION` 은 그대로라
> 옛 조합이 STEP 1 에서 안 걸리고 **STEP 4 `score` 불일치로 잡힌다.**
> 근거: `PHASE4_VERIFICATION_LOG.md` §17.8
>
> `_nortlim` 도 매번 같이 굽는다
> (`4014f363…` → `78607338…` → `93b04019…` → `658507e7…` → 현재 `f83ac915…`).
> **`.bit` 과 `.elf` 는 반드시 짝으로 갱신해라.** VERSION 이 `0x4E50_0101` 로
> 올라가서 옛 조합은 STEP 1 에서 멈춘다 (그게 의도한 동작이다).
> 근거: `PHASE4_VERIFICATION_LOG.md` §15.5

### 2.0.2 C 소유 RTL 지문 (`0daa431` 기준)

| 파일 | md5 | `fa85a25` 대비 |
|---|---|---|
| `rtl/event/event_adapter.v` | `38c263266df76b61b7f3ccbb102d59a6` | 무변경 |
| `rtl/event/event_accumulator.v` | `6a3488b09b35d77e9acc4dfd037a5219` | 무변경 |
| `rtl/control/c_event_control_top.v` | `3553d07003ea44c711128e3302b7c14e` | 무변경 |
| **`rtl/control/dual_head_control.v`** | **`313275d5db28c6418d5f7baf1739f39c`** | **교체** |
| `rtl/control/laser_head_controller.v` | `ec5fcf5e5dd8c241a6c4c3a9353e9295` | 무변경 |
| `rtl/control/laser_interlock.v` | `2b532426c6a17a30e740e8597c71c44a` | 무변경 |
| `rtl/control/servo_pwm.v` | `66849483d578ce9fa583a00566570eee` | 무변경 |
| `rtl/control/tracking_controller.v` | `1274f1f728079867b864701de91377d3` | 무변경 |
| `tb/control/tb_dual_head_control.v` | `c6a07d9db155aa80d998f2c0c7d654d2` | **교체** |
| `handoff/C_EVENT_CONTROL_HANDOFF.md` | `14038b805e99fee132a09cc451830c20` | v08 → **v09** |
| `docs/from_c/C_TO_A_REPLY_005.md` | `9faec2096e84b9474b576769cd3853a3` | 신규 |
| `docs/from_c/C_TO_A_APPROVAL_D3_A002_rev2.md` | `2852bb3cfc6ae8db2748e8696aa7dc5b` | 신규 |

**C RTL 을 갱신할 땐 md5 부터 비교해라.** 전체를 덮어쓰면 C 단독 브링업 top 이
딸려 들어와 A 통합 top 과 핀이 충돌한다.

> `npu_soc_cfull.bit`/`.xsa` 의 `.gitignore` 추적 제외는 **해제했다** (2026-08-27 2차).
> VIOLATED 라서 넣었던 것인데 이제 MET 이고 **보드용 정식 산출물**이다.
>
> `npu_test.elf` 는 다시 안 만들었다. 레지스터 맵과 PS7 설정이 A 단독 빌드와 같아서
> `npu_soc_cfull.bit` 위에서 그대로 돈다. **단 보드 실증은 [대기].**

> `.elf` 가 146,140 → 217,672 로 커졌다. `cpu_baseline.c` 의 FP32 중간버퍼(8192 float × 2)
> 때문이며 bss 라 DDR 에 잡힌다. 정상이다.

### 2.0.3 B V04 연속 프레임 외부 평가셋 (2026-08-28 검수)

| 항목 | 값 |
|---|---|
| 경로 | `b_to_a_temporal_sequences_v03_001/` — 비공개, Git 추적 제외 |
| 구성 | 무표적 270 + 표적 270 = 540 NPZ, 6시퀀스 × 90프레임 |
| 통합 content SHA-256 | `ff7d28e5c6120b637794db30a98f47f935a338e00f2d3d3d2e030c952fd68d2f` |
| 무표적 content SHA-256 | `f545c22a83b8db13fc37784b150cdb369b7ad267eb1985cf7c6f7017bb5d52bc` |
| 표적 content SHA-256 | `c59dea90447d86cb2398861e0b70b956098c19e643df492c613d2118029d24d1` |
| ZIP 선언 SHA-256 | `27623a2641b7746c9da8cabc1241a7af30f8c28c32b3d056c38ac5bf92a00cf1` |
| 전수 검수 | NPZ 540/540, metadata 12/12, 문서 2/2 일치 |
| 사용 제한 | **외부 Test 전용. 학습·Calibration·후보 선택 금지** |

ZIP 본체는 수신 폴더에 없어서 ZIP 바이트 해시는 재계산하지 못했다. 압축 해제된 실제
구성원은 Manifest 개별 SHA-256으로 전수 대조했다. 성능 판정 근거는
`results/b_temporal_v04_verification.md`다.

### 2.1 이전 지문 (v01 dummy — 대조용, 폐기)

| 파일 | md5 |
|---|---|
| `results/npu_soc.bit` | `c853ac303d92183aa42b36993bfbcc91` |
| `results/npu_soc.xsa` | `76f0fbb414fd05c213e6f2cc7a7fefc3` |
| `results/npu_test.elf` | `09a1275f9dd5c0daf89b167af696ca79` |

> **보드에 올리기 전에 md5 를 대조해라.** 여러 번 빌드하다 보면 어느 게 최신인지
> 헷갈린다. 위 3개는 서로 짝이다 (`.elf` 는 이 `.xsa` 에서 나왔다).

---

## 3. 규격 ↔ 구현 대조 (실측으로 확인된 것만)

| 항목 | 규격 값 | 구현 실측 | 확인 방법 |
|---|---|---|---|
| AXI Base | `0x4000_0000` | `0x40000000` | BD Address Editor 로그 + `XPAR_NPU_0_BASEADDR` |
| AXI Range | 4 KB | `0x00001000` | 동일 |
| VERSION | **`0x4E50_0101`** (v0.5) | 동일 | `tb_npu_axi` / `npu_mock` / `npu_test.c` STEP 1 |
| `0x58` / `0x5C` RO | CR A-003 변경 1 | 동일 | `tb_npu_axi` §18 / `tb_top_system_c` / `test_driver` §10 |
| `CTRL[5]` HW_START_EN | CR A-003 변경 2 | 동일 | `tb_npu_axi` §19 / `tb_top_system` CASE 3 / `tb_top_system_c` FRAME 3 |
| 클럭 | 100 MHz 단일 | `clk_fpga_0` 10.000 ns | `results/bd_timing.rpt` |
| IRQ | 61 (`IRQ_F2P[0]`) | 배선 확인, **번호는 미검증** | XSA `npu_bd.hwh` (§ 아래 주의) |
| Tensor | 64×64×2 CHW, 8192 B | 동일 | `tb_top_system` / `test_driver` |
| Heatmap | 8×8 → `cell*8+4` | case00 (36,28) ← cell(4,3) | `tb_npu_full` |
| Latency | — | **125,845 cycle = 1.258 ms** | `tb_npu_full`, `test_driver` |

> **IRQ 번호 주의:** 통합 Vitis(SDT) 는 `XPAR_FABRIC_NPU_0_IRQ_INTR` 을 만들지 않아
> `npu_test.c` 의 컴파일타임 검사가 건너뛴다. Zynq-7000 표준 매핑상 `IRQ_F2P[0] = 61` 이고
> 배선(`npu_0/irq → ps7/IRQ_F2P`)은 XSA 에서 확인했다. 인터럽트를 실제로 쓸 때 재확인한다.

---

## 4. 리소스 / 타이밍 (전체 시스템 bitstream 실측)

### 4.1 Block Design / Bitstream

**2026-08-30 재측정 (B `model_v04_demo` 반영본). 2026-08-28 판은 폐기다.**

| 항목 | A 단독 | **+ C 전 기능** | + C (`-nortlim`, 디버그) | + C stub (폐기) |
|---|---:|---:|---:|---:|
| Slice LUT | 1465 (2.75%) | **2324 (4.37%)** | 2164 (4.06%) | 1785 (3.36%) |
| Slice Register | 1393 (1.31%) | **2188 (2.06%)** | 2055 (1.93%) | 1565 (1.47%) |
| Block RAM Tile | 8 (5.71%) | **12 (8.57%)** | 12 (8.57%) | 8 (5.71%) |
| DSP48 | 12 (5.45%) | **18 (8.18%)** | 18 (8.18%) | 12 (5.45%) |
| WNS | +1.203 ns | **+0.618 ns MET** | +0.929 ns MET | +0.919 ns |
| WHS | +0.044 ns | **+0.043 ns** | +0.044 ns | +0.044 ns |

> **v03(08-28) 대비 변동: LUT +3 / +4 / +2, FF 0 / +1 / +1. BRAM·DSP 는 전부 동일.**
> Weight 는 BRAM INIT 문자열로만 들어가고 ROM 구조가 그대로라 논리량이 안 바뀌는 게 맞다.
> **BRAM 8/12 과 DSP 12/18 이 한 개도 안 움직인 것이 그 증거다.**
> 타이밍은 배치 변동이 있으므로 **MET 인지만 본다** (6 개 리포트 전부
> `All user specified timing constraints are met.`). 근거: 검증로그 §17.7·§17.7.1

> **`c_control_v08` 열은 폐기다.** 그때 `+ C 실물` 은 LUT 2204 / FF 2066 /
> **WNS -0.157 VIOLATED** 였고 `-nortlim`(LUT 2136 / WNS +0.835)만 보드에 구울 수
> 있었다. 원본은 `PHASE4_VERIFICATION_LOG.md` §12.6. **발표에 쓰지 마라.**

근거: `results/bd_util.rpt` · `bd_timing.rpt` · `bd_util_cfull.rpt` · `bd_timing_cfull.rpt`
· `bd_util_cfull_nortlim.rpt` · `bd_timing_cfull_nortlim.rpt` · `bd_*_cstub.rpt`

### 4.2 `top_system_c` OOC 배치배선 (C 전체 논리 포함)

| 조건 | LUT | FF | BRAM | DSP | WNS | WHS | 판정 |
|---|---:|---:|---:|---:|---:|---:|:---:|
| **기본 전략 (`model_v04_demo`, 08-30)** | **1975** | **1693** | 12 | 18 | **+0.197** | +0.106 | **MET** (reset fanout 인공물) |
| ~~기본 전략 (`c_control_v09` + CR A-003, 08-28)~~ | 1974 | 1692 | 12 | 18 | +0.155 | +0.048 | 폐기 |
| ~~기본 전략 (`c_control_v09`, 08-27)~~ | 1945 | 1690 | 12 | 18 | +0.531 | +0.120 | 폐기 |
| ~~기본 전략 (`v08`)~~ | 1871 | 1620 | 12 | 18 | -0.248 | +0.052 | ~~VIOLATED~~ 폐기 |
| ~~`-explore` (`v08`)~~ | 1871 | 1620 | 12 | 18 | +0.035 | +0.100 | ~~MET 여유 0.35%~~ 불필요 |
| ~~`-nortlim` (`v08`)~~ | 1790 | 1553 | 12 | 18 | +0.306 | +0.058 | ~~MET~~ 폐기 |

근거: `results/top_system_c_impl_util.rpt` · `top_system_c_impl_timing.rpt`

v08 → v09 의 FF +70 은 내역이 딱 맞았다 — C `*_eff` 8×8 = 64,
`*_active_q`/`*_fault_q` 2, A 의 SW1/SW3 2FF 동기화 4.
v09 → CR A-003 의 증분 내역은 `PHASE4_VERIFICATION_LOG.md` §15.4.1 에 있다.

**최악 경로에서 `dual_head_control` 이 빠졌다.** OOC 최악 경로는
`s_axi_aresetn` → FF 의 리셋 핀이고, 논리 1 단에 배선 98% 인
OOC 인공 input delay 2.000 ns 짜리다. **실제 논리 경로가 아니다.**
목적지는 매 빌드 바뀐다 — `r_scratch_reg` → `arm_sync_reg` → `q_safe_limit_reg` →
08-30 은 `u_c/u_event_accumulator/r1_a_reg[10]/CLR` (논리 1 단, 배선 **98.504%**).
판정은 BD 수치(§4.1)로 한다. BD `-cfull` 최악 경로는 08-30 기준
A 자신의 Requantizer 덧셈 체인(`u_req/sum3_reg[24]` → `q_reg[2]`, 20 단, CARRY4 15)이다.

### 4.3 수치 읽을 때 주의 — 어느 열이 무엇을 포함하나

```text
BD "+ C 전 기능" 열: src_* 가 xlconstant 0 이라 event_adapter Binning 곱셈기가 빠져 있다.
                     servo_pos_stat / control_stat 도 소비처가 없어 빠져 있다.
                     -> 실제 보드에 굽는 물건의 정직한 수치다.

OOC 4.2 열         : C 논리가 전부 들어 있다. 실제 Event Source 가 붙었을 때의 규모다.
                     -> "C 를 포함하면 얼마인가" 는 이쪽을 봐라.

"+ C stub" 열      : A 가 만든 자리표시자. **폐기.** 과거 비교용으로만 남긴다.
```

### 4.4 과거 타이밍 위반 — **해결 완료 (`c_control_v09`)**

```text
Source      : q_safe_limit2_reg[22]/C   (AXI 0x50 SAFE_LIMIT2)
Destination : u_c/u_dual_head_control/u_laser_interlock/on_count_reg[4]/D
Logic Levels: 14   Data Path 10.195 ns (배선 63%)
원인        : rtl/control/dual_head_control.v:116-124 runtime_limit_values_ok 조합 cone
소유        : C (§5.4 — A 가 못 고친다)
요청        : A_TO_C_V01_REQUEST_001.md 요청 1  [완료]
해결        : C 가 Runtime Limit 8개 값을 원자 등록해 조합 cone 절단.
현재        : 전 기능 -cfull MET. 최악 경로는 A 의 Requantizer 로 이동했다.
              -nortlim 은 디버그 전용. 수치는 §4.1 표가 정본이다.
```

**추론 지연 125,845 cycle = 1.258 ms 는 무변경.** C 가 붙어도 NPU 경로는 안 바뀐다.
Event Tensor 전송 8192 cycle = 82 us 가 앞에 붙어 합계 약 1.34 ms.
Event Window 33.333 ms 대비 여유 25 배.

---

## 5. 버전을 올려야 하는 시점

| 트리거 | 올릴 항목 | 그 다음 할 일 |
|---|---|---|
| B 실물 weight/golden 도착 | `WEIGHT`, `GOLDEN`, `MODEL` → `_dummy` 제거 | **[완료] 2026-08-26 `model_v03`.** 절차: `pack_weights.py` → `gen_requant_tv.py` → `gen_test_tensor_c.py` → `gen_int8_weights_c.py` → `dump_fp32_weights.py` → TB 6종 × 3 케이스 → `make test` / `make cpu` → impl 재측정 → BD 재빌드 → ELF |
| B 새 weight (v04 이후) 도착 | `MODEL`/`WEIGHT`/`GOLDEN` | 위 절차 그대로 반복. `results/` 근거파일도 전부 재생성 (§35) |
| B `model_v04` 재학습 전달물 도착 | `MODEL`/`WEIGHT`/`GOLDEN`/`TESTVEC` | `A_TO_B_V05_RETRAIN_REQUEST_001.md` 합격 기준부터 검수. V04 540개는 마지막 외부 평가에만 사용 |
| Phase 4 보드 시험 통과 | `a_soc_v01 @ 2026-08-24` 는 **폐기** (v01 dummy weight 기준) | 새 시험 필요: `a_soc_v02` ELF + `npu_soc_cfull.bit` |
| C Event 모듈 도착 | `C_EVENT = c_event_v04` | **[완료] 2026-08-27.** `run_bd.tcl -cfull` 신설. `INPUT_SRC=1` 경로는 `tb_top_system_c` 로 검증. **실보드는 [대기]** |
| C Control 모듈 도착 | `C_CONTROL = c_control_v08` | **[완료] 2026-08-27.** `c_module_stub.v` 는 `-stub` 빌드 전용으로 남김. 타이밍 재측정 완료 (§4) |
| ~~C 가 타이밍 수정본을 주면~~ | `C_CONTROL` **v08 → v09** | **[완료] 2026-08-27.** `-cfull` 재빌드 MET. §4 표 갱신 완료 |
| ~~CR A-003 승인이 나면~~ | `INTERFACE` **v0.4 → v0.5**, `A_SOC` **v01 → v02** | **[완료] 2026-08-28.** 0x58/0x5C RO + CTRL[5] HW_START_EN. VERSION `0x4E50_0101`. 전량 재빌드 |
| 레지스터 맵 변경 | `INTERFACE`, `PROJECT_SPEC` | **§22 CHANGE REQUEST 먼저.** 코드부터 고치지 않는다 |

---

## 6. 통합 순서 (§28) 와 현재 위치

```text
Integration 1  B <-> A   Golden Input -> NPU RTL -> Layer 비교
                         [x] model_v03 실물 weight bit-exact 통과  2026-08-26
                         [x] V04 연속 외부셋 540개 검수/전수 추론 2026-08-28
                         [x] model_v04_demo 통합                  2026-08-30
                             48/48 PASS. 골든 x=36 y=28 score=43 (검증로그 §17)
                         [x] B 파트 COMPLETE                      B 통보 2026-08-30
                             ** 최종 ZIP 파일 자체는 A 미수령. §17.9.0 **
                         [ ] model_v04 FINAL                      미승인. 외부 Test 미평가

Integration 2  C Event <-> A NPU     Event -> Tensor -> NPU
                         [x] 포트/경로는 TB(CASE2)로 검증
                         [x] C 실물 모듈 통합               2026-08-27
                         [x] tb_top_system_c 37 check x 3 case PASS
                             C Event Stream -> NPU 입력버퍼 8192 B 전량 일치
                             -> golden 좌표 재현
                         [ ] 실제 Event Source 연결          <- CR A-004 [C 승인 대기]. src_* 현재 0

Integration 3  A NPU <-> C Control   target_x/y -> Tracking -> Servo
                         [x] 레지스터 창구 검증 완료
                         [x] C 실물 모듈 통합               2026-08-27
                         [x] laser_en fail-closed 확인 (arm_hw=0 이면 항상 0)
                         [ ] 서보 실물 구동                  <- 하드웨어 대기
                         [x] 100 MHz 전 기능 MET             §4.1 표 참조 (2026-08-28 재측정)
                         [x] 0x58/0x5C RO 로 Servo/Interlock 상태 관측   2026-08-28
                         [x] Direct START (CTRL[5])                      2026-08-28

Integration 4  전체 + 보드
                         [x] A-only bitstream / XSA / ELF 생성
                         [x] A-only 보드 STEP 1~5 PASS       2026-08-24
                         [x] A+C bitstream / XSA 생성        2026-08-27
                         [ ] A+C 전 기능 보드 STEP 1~7       <- A 재시험 (새 ELF 필요)
                         [ ] B/C 포함 Closed-loop 실보드     <- model_v04/Bridge/C 실측 대기
```

`[~]` = A 쪽 준비는 끝났고 상대 산출물만 기다리는 상태 (§23 준수).
