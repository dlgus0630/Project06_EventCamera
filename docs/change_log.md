# Change Log — 공유 규격 변경 이력

> spec §5.4 공유 파일. 규격이 바뀔 때마다 여기에 한 줄 추가한다.
> 상세는 각 문서의 변경 이력 절과 `docs/freeze/` 의 요청서를 본다.

| 날짜 | 문서 | 버전 | 변경 | 근거 | 승인 |
|---|---|---|---|---|---|
| 2026-08-20 | 공통 지침 | v1.1 | Quantization / Weight Layout OIHW / Requantize Q24 Freeze | B 요청 | A, B |
| 2026-08-20 | 공통 지침 | v1.2 | Label Mapping Freeze (`target = cell*8+4`, `[Y][X]`) | B 요청 | A, B |
| 2026-08-21 | 공통 지침 | **v1.3** | §8.1 Conv 경계 규칙 Freeze (Padding=1 / Cross-Correlation / flip 없음) | `docs/freeze/D3_B_to_A_CNN_Convolution_Freeze_Request.md` | **A 승인 · B 확인 대기** |
| 2026-08-21 | 공통 지침 | v1.3 | §7.4 Tensor Memory Order = CHW | `docs/freeze/D3_FREEZE_REQUEST_A_001.md` 1 | A · **B/C 대기** |
| 2026-08-21 | 공통 지침 | v1.3 | §7.3 Event Tensor 전달 = Direct Handshake (`ext_*`) | 동 5 | A · **C 대기** |
| 2026-08-21 | 공통 지침 | v1.3 | §14.2 Argmax Tie-Break = FIRST_MAX (strict `>`) | 동 3 | A · **B 대기** |
| 2026-08-21 | 공통 지침 | v1.3 | §16.1 `target_valid = score > SCORE_TH` | 동 4 | A · **B 대기** |
| 2026-08-21 | 공통 지침 | v1.3 | §18.1 A NPU Core 실측 기록 (기록, 규격 변경 아님) | Phase 1 | — |
| 2026-08-21 | 개발 계획 | **v1.2** | PE 8 유지 결정 / 실측 리소스·Latency / Zybo board file 위험 / 진척 | Phase 1 | — |
| 2026-08-21 | 역할 분담 | v1.3 | §17 진척 현황 추가 (역할 내용 변경 없음) | Phase 1 | — |
| 2026-08-21 | interface_contract | v0.2 | v1.3 반영 위치 대조표 추가 | Phase 1 | — |
| 2026-08-21 | 공통 지침 / 개발 계획 / Handoff | — | **Timing 수치를 합성 추정 → 배치배선 실측으로 교체** (WNS +1.455 → +0.266 ns, Fmax 102.7 MHz). LUT 1410 → 1373 | `results/npu_core_impl_timing.rpt` | — |
| 2026-08-21 | 공통 지침 | **v1.4** | **§20.1 신규 — AXI Register Bit Field 전체 표 + Base `0x4000_0000`** | `docs/freeze/D3_FREEZE_REQUEST_A_002.md` | A · **C 대기** |
| 2026-08-21 | 공통 지침 | v1.4 | §20.1 `CTRL.INPUT_SRC` 신규 (0=PS/AXI 적재, 1=C 직결) | 동 §2.1 | A · **C 대기** |
| 2026-08-21 | 공통 지침 | v1.4 | `0x38 VERSION` / `0x3C INBUF_ADDR` / `0x40 INBUF_DATA` / `0x44 SCRATCH` 추가 (§20 "뒤에 추가" 규칙 준수, 기존 Offset 무변경) | 동 §2.9~2.11 | A |
| 2026-08-21 | 공통 지침 / 개발 계획 / interface_contract / Handoff | — | **리소스·타이밍 수치 전면 교체.** `npu_pe` 에 `use_dsp="yes"` 적용 → npu_core LUT 1373→**573**, WNS +0.266→**+0.994 ns**. 전체 시스템 bitstream LUT **1310** / WNS **+0.714 ns** / Fmax **107.7 MHz** | `results/bd_timing.rpt`, `build/top_system_impl_timing.rpt` | — |
| 2026-08-21 | 공통 지침 / 개발 계획 | — | **정정: "Zybo board file 미설치" 는 오기록.** `~/.Xilinx/Vivado/2024.2/xhub/board_store/` 에 이미 존재. 해당 리스크 항목 해소 | `get_board_parts *zybo*` | — |
| 2026-08-21 | 개발 계획 | **v1.3** | Phase 2 결과 반영 / §17.3 board file 정정 / §23 리스크 갱신 | Phase 2 | — |
| 2026-08-21 | 역할 분담 | **v1.4** | §17 진척 갱신 — A Phase 2 완료 (역할 내용 변경 없음) | Phase 2 | — |
| 2026-08-21 | interface_contract | **v0.3** | §10 신규 — AXI Register 계약 / C 연결 방법 / PS 폴링 규칙 | Phase 2 | A · **C 대기** |

| 2026-08-21 | 공통 지침 | **v1.5** | **기구 변경: Pan/Tilt 1개 → 2개 분리.** §15.0 / §15.2 신규 (PT#2 좌표 변환), §17 SAFE_LIMIT2 필수화, §20/§20.1 에 `0x48`~`0x54` 추가 | `docs/freeze/D3_FREEZE_REQUEST_A_002.md` rev.2 | A · **C 대기** |
| 2026-08-21 | 공통 지침 | v1.5 | §15.2 `PAN2_CMD = f(error_x)` 금지 명문화 (레이저가 오차를 따라가는 오구현 방지) | 동 §2.13 | A · **C 대기** |
| 2026-08-21 | 공통 지침 / 개발 계획 | — | **수치 갱신** (PT#2 Register 4개 추가분). 전체 시스템 LUT 1310→**1441**, FF 1264→**1392**, WNS +0.714→**+0.782 ns**. NPU Core 는 무변경 | `results/bd_timing.rpt` | — |
| 2026-08-21 | 개발 계획 | **v1.4** | §16.1 개정 (카메라+레이저 한 몸 → 2 헤드), §16.2 좌표 변환 신규, §16.3 SAFE_LIMIT2, §21 일정, §23 리스크 4건 추가 | Pan/Tilt 2 헤드 | — |
| 2026-08-21 | 역할 분담 | **v1.5** | §17 C 작업 항목 5개 추가 (Servo 4채널 / 좌표변환 / OFFSET 실측 / SAFE_LIMIT2 / 전원) | 동 | — |
| 2026-08-21 | interface_contract | **v0.4** | §11 신규 — Pan/Tilt 2 헤드 계약 | 동 | A · **C 대기** |

| 2026-08-21 | 역할 분담 | **v1.6** | §17 A Phase 3 완료 반영 (PS 소프트웨어 / C 통합 사전검증). 역할 경계 변경 없음 | Phase 3 | — |
| 2026-08-21 | (규격 변경 아님) | — | **A Phase 3**: `sw/` PS 드라이버·시험프로그램 추가, 호스트 목으로 45 check 검증, Vitis ELF 빌드. `rtl/integration/c_module_stub.v` 자리표시자로 C 통합 타이밍 사전측정 (LUT 1441→1785, WNS +0.782→**+1.121 ns**, 100MHz MET) | `docs/PHASE3_PS_SOFTWARE_REPORT.md` | — |
| 2026-08-22 | 공통 지침 / 개발 계획 / 역할 분담 | 운영 정정 | **Dataset/Label Target 경계 명확화.** 단일 지정 표적의 Event Tensor와 실제 표적 중심을 학습에 사용하고, 레이저 포인터는 추론 이후의 출력 장치로 한정. Red Laser 기반 Sample은 최종 학습에서 제외하고 B가 실제 표적 Label 방식으로 교체 | 설계 재검토 | A · **B 확인 필요** |
| 2026-08-22 | 공통 지침 / 개발 계획 / 역할 분담 | 인터페이스 무변경 | Tensor `64×64×2`, Heatmap `8×8`, 좌표 Mapping, Quantization, NPU RTL, A→C `target_*`, C Tracking/Servo/PT#2 좌표변환은 그대로 유지 | 동 | — |
| 2026-08-24 | (규격 변경 아님) | — | **Phase 4 준비: 새 개발 PC 에서 전체 재빌드.** TB 6종 / 호스트 45 check / npu_core·top_system OOC / BD bitstream+XSA / C stub / ELF 전부 재생성. **리소스·타이밍 수치가 이전 PC 와 완전히 일치** (LUT 1441 / FF 1392 / WNS +0.782 / WHS +0.043) | `docs/PHASE4_VERIFICATION_LOG.md` | — |
| 2026-08-24 | (증거파일 정정) | — | **`results/npu_core_impl_*.rpt` · `npu_core_*.rpt` 가 `use_dsp="yes"` 이전 값(LUT 1373·1410 / DSP 4 / WNS +0.266)으로 남아 있던 것을 실측 재생성으로 교체** (LUT 573 / DSP 12 / WNS +0.994). 문서 본문은 이미 갱신값이었고 증거파일만 낡아 있었다 (§35 위반 해소) | `results/npu_core_impl_util.rpt` 등 | — |
| 2026-08-24 | (신규 문서) | — | `docs/integration_manifest.md` 작성 (§27 버전표 — TODO_LATER §2.6 미작성 항목이었음). `docs/PHASE4_BOARD_TEST_GUIDE.md` / `docs/PHASE4_VERIFICATION_LOG.md` 추가 | §27 | — |
| 2026-08-24 | 역할 분담 | v1.6 유지 | §17 A 항목에 Phase 4 준비 진척 추가. **역할 경계·규격 변경 없음** | Phase 4 | — |
| 2026-08-24 | (빌드 환경) | — | **통합 Vitis 전용 ELF 빌드 경로 `sw/build_vitis_unified.py` 추가.** classic IDE 없는 설치에서 `xsct build_vitis.tcl` 이 `--classic option is only supported by full Vitis installation` 으로 실패. `build_vitis.tcl` 은 classic PC 용으로 유지 | `docs/PHASE4_VERIFICATION_LOG.md` §8 | — |
| 2026-08-24 | (스크립트) | — | `run_impl.tcl` / `run_impl_top.tcl` / `run_synth.tcl` 이 리포트를 `build/` 에만 쓰던 것을 `results/` 로 직접 쓰게 수정 (증거파일이 낡는 원인). `run_sim.sh` Vivado 탐색 후보에 `$HOME/xilinx` 추가 | 동 §9 | — |
| 2026-08-24 | 공통 지침 / 개발 계획 / 역할 분담 / interface_contract / Handoff / README / Phase2 리포트 | 파생값 정정 | **전체 시스템 Fmax `107.7 MHz` → `108.5 MHz`.** WNS 가 v1.5 에서 +0.714 → +0.782 ns 로 갱신될 때 Fmax(= 1000/(10−WNS)) 를 같이 고치지 않아 남아 있던 값. 실측 WNS 는 변동 없음(+0.782). **이력 기록의 "+0.714 / 107.7" 은 그대로 둔다** | `results/bd_timing.rpt` | — |
| 2026-08-24 | PHASE4_BOARD_TEST_GUIDE | 절차 정정 | **§3.1 신규 — `.bit` 만 구운 단계에서 LD0 소등은 정상.** `FCLK_RESET0_N` 이 `ps7_init` 전까지 asserted 라 `hb_cnt` 가 0 고정. LD0 확인 시점을 ELF 실행 이후로 옮기고 §8 B-2 재작성. LD13/LD12 색(빨강/노랑) 명기, `ttyUSB0` 소실은 정상(A-2') 추가 | `ps7_init.tcl:223` `FPGA_RST_CTRL=0` · `npu_bd.hwh` | — |
| 2026-08-24 | (실측 기록) | — | **Phase 4 보드 시험 PASS.** Zybo Z7-20 실물에서 STEP 1~5 전부 통과 — `VERSION=0x4E500100` / `INBUF_ADDR=8192` / **`x=52 y=28 score=127 cycle=125845`** (`tb_npu_full` golden 과 일치) / 32 회 반복 cycle 편차 0. LD0 heartbeat·LD2 target_valid 육안 확인. `integration_manifest` `BOARD_VERIFIED = a_soc_v01 @ 2026-08-24` 로 갱신, `TEAM_ROLE_PLAN §17` 실보드 항목 `[x]` | `results/board_uart_log.txt` · `PHASE4_VERIFICATION_LOG.md` §10 | — |
| 2026-08-24 | (도구) | — | `tools/uart_log.py` 추가 — picocom/screen 없는 PC 용 UART 모니터 겸 로그 저장기. `exclusive=True` 로 포트 중복 점유(통합 Vitis Serial Monitor) 를 즉시 알려주고 자동 재연결한다 | 동 §10.3 | — |
| 2026-08-24 | Phase1/Phase2 리포트 / 역할 분담 | 수치 정정 | **`tb_npu_axi` 검증 개수 `74 check` → `84 check`.** v1.5 에서 PT#2 레지스터(`0x48`~`0x54`)를 추가할 때 늘어난 10 항목이 일부 문서에 반영 안 돼 있었다 (`PHASE1_TO_PHASE3_VERIFICATION_REPORT.md` §231 에서 이미 지적됨). 실측 로그가 정본 | `build/xsim_tb_npu_axi.log` `[PASS] tb_npu_axi : 84 check 전부 일치` | — |
| 2026-08-24 | Phase4 로그 / 역할 분담 / manifest / TODO / 가이드 | 상태 기록 정정 | 공식 §11은 **7/7**, 추가 검증은 **4/4**로 분리. 보드 실측 표 16행에 맞춰 **기능 판정 16/16**으로 통일하고 남아 있던 보드 대기 표기를 완료로 변경. Phase 4 필수 증거는 UART 로그이며 사진은 요구하지 않고, 영상은 B/C 통합 후 최종 시연 때 1개만 촬영 | `results/board_uart_log.txt` · `docs/PHASE4_VERIFICATION_LOG.md` §10 | — |

## 대기 중인 요청

```text
D3_FREEZE_REQUEST_A_001   A -> B/C   B/C 승인 회신 대기
                          회신 오면 v1.5 §21 의 [~] 5개를 [x] 로 올리고 v1.6 배포

D3_FREEZE_REQUEST_A_002   A -> C     rev.2 작성 완료, C 승인 대기
                          (AXI Register Bit Field + Pan/Tilt 2 헤드 좌표 변환)
                          npu_axi.v 는 이 제안대로 구현·검증 완료 (84 check PASS).
                          C 회신 필요:
                            1. 0x20~0x34 / 0x48~0x54 방향
                            2. §2.13 좌표 변환식 동의 여부   <- 제일 중요
                            3. SAFE_LIMIT2 필수화 동의
                          회신 오면 v1.6 에서 [x] 로 올린다.
```

---

## 2026-08-26 — B `model_v03` 통합

| 날짜 | 문서 | 버전 | 변경 | 근거 | 승인 |
|---|---|---|---|---|---|
| 2026-08-26 | (규격 변경 아님) | — | **B `model_v03` 산출물 통합.** `weights/` 교체(`conv{1..4}_weight_int8.mem`, `requant_M.mem`, `scales.json`, `tiny_cnn_fp32_model_v03.pt`), `tools/pack_weights.py` 로 `w_bank0..7.mem` 재생성, `test_vectors/case00..02/` 신설, `requant_tv.txt` 재생성(3150 case), `sw/test_tensor.h` 재생성 | B repo commit `5134b6f` | A |
| 2026-08-26 | (규격 변경 아님) | — | **골든 값 교체.** case00 `x=36 y=28 score=8` / case01 `x=4 y=4 score=126` / case02 `x=4 y=4 score=0`. 이전 v01 dummy 값 `x=52 y=28 score=127` 은 폐기. 추론 지연 125845 cycle 은 무변경(데이터 무관) | RTL 회귀 3케이스 × 6 TB = 18/18 PASS | A |
| 2026-08-26 | (TB 버그 수정) | — | **`target_valid` 기대값 하드코딩 제거.** TB 3곳이 `valid=1` 을 상수로 기대해 무표적 벡터(case02, score=0)에서 거짓 FAIL. RTL(`argmax_decoder.v:76`)은 처음부터 `(best > score_th)` 로 정상. 규격·RTL 무변경, TB 만 수정 | `tb/npu/tb_npu_full.v`, `tb/integration/tb_top_system.v` (TARGET_VALID + STATUS clean) | A |
| 2026-08-26 | 역할 분담 | 운영 정정 | **PS CPU FP32/INT8 Baseline 측정 주체 B → A 이관.** 사유: 보드가 A에게 있어 측정이 빠르다. FP32 weight 는 B checkpoint 에서 A가 직접 추출했으므로 B 추가 작업 없음. 역할 경계 변경이 아니라 측정 주체만 이동 | `A_TO_B_V03_REQUEST_001.md` §1 | A · **B 확인 필요** |
| 2026-08-26 | (규격 변경 아님) | — | **PS CPU Baseline 구현 추가.** `sw/cpu_baseline.{c,h}` — INT8 경로가 Golden 과 레이어별 bit-exact (21 check PASS). `sw/npu_test.c` step 6 에서 보드 실측. weight 헤더 생성기 `tools/gen_int8_weights_c.py` · `tools/dump_fp32_weights.py` 신규 | `sw/sim/test_cpu_baseline.c` | A |
| 2026-08-26 | (규격 변경 아님) | — | **`SCORE_TH` 는 계속 `[대기]`.** B 실측 무표적 판별 AUC `0.2972` (0.5 미만 = 역상관). 표적 median 13.0 vs 무표적 median 40.5 라 어떤 임계값으로도 분리 불가. 공통 규격 기본값 `0` 유지하고 A 는 PS 소프트웨어 시간축 게이트로 대응한다 (레지스터 맵 무변경 → §22 대상 아님) | B `results/model_v03_score_th_calibration_report.md` | A · **B 회신 대기** |

---

## 2026-08-27 — B 무표적 전달물 검수 · C 실물 통합

| 날짜 | 문서 | 버전 | 변경 | 근거 | 승인 |
|---|---|---|---|---|---|
| 2026-08-27 | (규격 변경 아님) | — | **B 무표적 전달물 수신·검수.** NPZ 450 + Session JSON 6 + Manifest 1. **파일별 SHA-256 456 개 전부 일치, 불일치 0.** shape `(64,64,2)` / dtype `int8` / split 250·100·100 전부 Manifest 일치. ZIP 원본은 작업 폴더에 없어 ZIP 전체 해시만 미검증 | `b_to_a_no_target_v03_001/`, `B_TO_A_V03_RESPONSE_001.md` | A |
| 2026-08-27 | (규격 변경 아님) | — | **B 전달물 = 진단 데이터이지 모델 수정본이 아니다.** B 는 재학습하지 않았고 `model_v03/weight_v03/golden_v03/testvec_v03` 유지. 따라서 `weights/` · 골든 · 비트스트림 교체 없음. **무표적 오검출(AUC 0.2972)은 여전히 미해결** | B 회신 §3.4 | A · B |
| 2026-08-27 | (측정 기록) | — | **연속 프레임 게이트 검증 불가 확인.** NPZ 450 개 `frame_sequence_index` 전수 분석 결과 인접 표본쌍 **444 개 중 프레임 간격 1(연속) 인 것 0 개.** `save_cooldown_frames` 가 motion 5 / quiet 15 다. → 연속 프레임 시퀀스를 `A_TO_B_V04_REQUEST_001.md` 요청 1 로 올림 | A 직접 측정 | A · **B 대기** |
| 2026-08-27 | (측정 기록) | — | **무표적 450 중 100 개(quiet 3 Session)는 사실상 all-zero 텐서.** Event Count 중앙값 0. AUC 0.2972 를 만든 건 사실상 motion 350 개다 | `no_target_v03_manifest.json` `session_summaries` | A |
| 2026-08-27 | `B_TO_A_FREEZE_APPROVAL_001.md` | — | **정정 반영 안 함 (의도적).** B 가 커밋 `09e8e8e3` 에서 §1-4 를 정정했다고 회신했으나 A 로컬 사본은 아직 `case00=127 / case01=81` 옛 값이다. B 서명 문서라 A 가 수치만 고칠 수 없다 (§5.4 / §23). **원본 파일 수신 전까지 "정정 반영 완료"로 표시하지 않는다** | `A_TO_B_V04_REQUEST_001.md` 요청 2 | **B 대기** |
| 2026-08-27 | (규격 변경 아님) | — | **C 실물 RTL 통합.** C repo commit `fa85a259`. `rtl/event/` 2 종 + `rtl/control/` 6 종 **무수정** 복사 (md5 기록: `PHASE4_VERIFICATION_LOG.md` §12.1). TB 10 종 + C 회신 문서 8 종 동반. 모듈 이름 충돌 0 건. **C TB 자동판정 재현: C 저장소 clone 13 종 287 check / A 이식본 9 종 213 check, 둘 다 errors=0.** 차이 74 check 는 이식 안 한 board_io 계열 3 종 | `A_TO_C_V01_REQUEST_001.md` §8.1 | A |
| 2026-08-27 | (규격 변경 아님) | — | **통합 top 은 `top_system` 을 감싼 신규 파일.** `rtl/integration/top_system_c.v` (A 소유). `top_system` 포트·동작 무변경 → Block Design 과 `tb_top_system` 17 check 그대로 통과. **레지스터 맵 0 비트 변경 → §22 CHANGE REQUEST 없이 진행 가능** | 〃 | A |
| 2026-08-27 | (규격 변경 아님) | — | **A/C end-to-end 검증 통과.** `tb/integration/tb_top_system_c.v` 신규 25 check. C Event Stream → NPU 입력버퍼 8192 B 전량 일치 → golden 좌표 재현. 3 case × 2 프레임 전부 일치. 전체 회귀 **16 TB × 3 case = 48/48 PASS** | `PHASE4_VERIFICATION_LOG.md` §12.4 / §12.5 | A |
| 2026-08-27 | **`CHANGE_REQUEST_A_003`** | 신규 | **§22 변경요청 3 건 제출.** ① `0x58 SERVO_POS_STAT` / `0x5C CONTROL_STAT` RO 신설 ② Direct START (`CTRL.HW_START_EN` + `top_system.hw_start`) ③ Event Window 10 ms → **33.333 ms**. 셋 다 **승인 전까지 구현 안 함**, 상태 **[대기]** | `docs/from_c/C_TO_A_REPLY_004.md` §3 · §5 / B 회신 §1.2 (30 FPS) | **C 대기** |
| 2026-08-27 | (규격 변경 아님) | — | **START 소유권은 PS-managed 로 잠정 결정.** `INPUT_STAT[1] TENSOR_READY` 폴링 → `CTRL.START`. 레지스터 맵 변경 0. Direct 방식은 CR A-003 변경 2 로 [대기]. **PS 지연 예산: TENSOR_READY 후 한 Window(33.333 ms) 안에 START** | `PHASE4_VERIFICATION_LOG.md` §12.3 | A · **C 대기** |
| 2026-08-27 | (측정 기록) | — | **100 MHz 타이밍 위반 1 건 발견.** C `dual_head_control.v:116-124` 의 `runtime_limit_values_ok` → `*_eff` mux → `clamp_u8` → `laser_interlock` 자격판정 → `confirm/on_count` 가 논리 14 단 조합 cone. **BD WNS -0.157 ns / OOC -0.248 ns VIOLATED.** 배선이 63%. `rtl/control/` 은 C 소유라 A 가 못 고침 (§5.4) | `results/bd_timing_cfull.rpt`, `results/top_system_c_impl_critpath.rpt` | **C 대기** |
| 2026-08-27 | (규격 변경 아님) | — | **A 우회 3 종 (C 파일 무수정).** ① `top_system_c` parameter `RUNTIME_LIMIT_SUPPORT`(기본 1). 0 이면 `LASER_CTRL[8]` 을 0 으로 묶어 cone 제거 → **BD WNS +0.835 ns MET**. 정적 한계는 그대로 강제 ② `servo_pos_stat`/`control_stat` 1 cycle 등록 (등록 전 OOC WNS -1.904 → -0.097) ③ PS 설정 레지스터 1 cycle 등록 | `A_TO_C_V01_REQUEST_001.md` 요청 1 | A · **C 대기** |
| 2026-08-27 | (규격 변경 아님) | — | **통합 XDC 신설.** `constraints/zybo_z7_20_cfull.xdc` — servo JD1~JD4 (T14/T15/P14/R14), `laser_en` JD7 (U14, DRIVE 4 SLEW SLOW), `laser_arm_hw` SW1 (P15), `emergency_stop_hw` SW3 (T16). **`laser_arm_hw` 를 상수 0 으로 안 묶은 이유: 묶으면 interlock 논리가 최적화로 사라져 §35 위반.** 대신 시험 절차에서 SW1 DOWN 유지 | `docs/from_c/C_TO_A_REPLY_004.md` §6 | A · **C 대기** |
| 2026-08-27 | `.gitignore` | — | **B 비공개 전달물 추적 제외.** `b_to_a_no_target_v03_001/` — B 가 "공개 Git 제외" 조건으로 직접 전달했다 (B 회신 §1.1). **파일은 안 지운다. 추적만 안 한다.** 타이밍 VIOLATED 인 `results/npu_soc_cfull.bit`/`.xsa` 도 제외 (구우면 안 되는 물건). 측정 근거 `.rpt` 는 추적 유지 | B 회신 §1.1 | A |

---

## 2026-08-27 (2차) — C `c_control_v09` 반영 · 100 MHz 차단 해소

| 날짜 | 문서 | 버전 | 변경 | 근거 | 승인 |
|---|---|---|---|---|---|
| 2026-08-27 | `handoff/C_EVENT_CONTROL_HANDOFF.md` | v08 → **v09** | **C 수정본 선별 이식.** C repo `fa85a25` → **`0daa431`** (수정 커밋 `7ab88ce`, PR #18). `fa85a25` 대비 **A 가 쓰는 RTL 중 바뀐 건 `dual_head_control.v` 1 개뿐** — 나머지 7 종 md5 동일 확인 후 미변경. `component_manual_test_top.v` 등 C 단독 부품시험 6 종은 **미이식** (A 통합 top 과 핀 충돌) | `PHASE4_VERIFICATION_LOG.md` §13.1 | A |
| 2026-08-27 | (규격 변경 아님) | — | **100 MHz 차단 해소.** C 가 `dual_head_control.v` 의 Runtime Limit **8 개 값 자체를 원자 등록**하도록 고쳤다. A 제안(판정 비트 1 개만 등록)보다 안전 — 판정만 등록하면 AXI write 전이 중 "이전 판정 + 새 raw 값"이 한 cycle 샌다. **BD `-cfull` WNS -0.157 → +0.548 ns MET / OOC -0.248 → +0.531 ns MET** | `results/bd_timing_cfull.rpt` · `top_system_c_impl_timing.rpt` | A · C |
| 2026-08-27 | (규격 변경 아님) | — | **`-nortlim` 우회 폐기.** 전 기능 빌드가 닫히므로 `RUNTIME_LIMIT_SUPPORT=0` 은 기능 격리 디버그 스위치로 강등. **보드용 정식은 `npu_soc_cfull.bit`** (md5 `0c65413fa243943cd65bbe7b33aeaf4f`). 구 RTL 기준 `_nortlim` 산출물이 잘못 구워질 위험이 있어 새 RTL 로 재생성 (md5 `78607338ab918a736411e1a2c9b2ddba`) | 〃 | A |
| 2026-08-27 | `.gitignore` | — | **`results/npu_soc_cfull.bit`/`.xsa` 추적 제외 해제.** VIOLATED 라서 넣었던 것인데 MET 이 됐고 보드용 정식 산출물이다. `b_to_a_no_target_v03_001/` 제외는 **유지** | `PHASE4_VERIFICATION_LOG.md` §13.6 | A |
| 2026-08-27 | (규격 변경 아님) | — | **SW1/SW3 2FF 동기화 추가 (A 소유 wrapper).** `laser_arm_hw`(SW1/P15) · `emergency_stop_hw`(SW3/T16) 은 기계 스위치인데 동기화 없이 C `laser_interlock` 자격판정에 직결돼 있었다. metastability 가 안전 블록에 유입되는 구조. `top_system_c.v` 안에서 2 단 FF 로 수신. reset 기본값 fail-closed (`arm=0`, `estop=1`) — estop=1 이 C `arm_seen_low` 재무장 래치를 전원인가 직후 반드시 트리거해 **스위치 올린 채 전원 인가 시 자동 점등을 막는다.** C 파일 무수정 (§5.4) | `PHASE4_VERIFICATION_LOG.md` §13.3 | A |
| 2026-08-27 | (측정 기록) | — | **RTL 회귀 16 TB × 3 case = 48/48 PASS.** C 이식 직후 1 회 + 2FF 추가 후 1 회, 총 2 회 재현. `tb_dual_head_control` 이 33 → **43 check** (T8 원자적용 6 + T9 invalid 전이 4). **A 이식본 9 종 합계 213 → 223 check.** `tb_top_system` 17 check 그대로 통과 = A 단독 경로 무손상 | `PHASE4_VERIFICATION_LOG.md` §13.4 | A |
| 2026-08-27 | (주의 사항) | — | **223 과 341 을 섞지 마라.** 223 = A 저장소 이식본 9 종. 341 = C 저장소 전량 13 종 (C 회신 §7). A 가 안 가져온 `tb_board_io` / `tb_dual_head_board_io` / `tb_ky008_laser_board_io` 등이 341 에 포함된다. 포함 범위가 다르다 | 〃 | A |
| 2026-08-27 | **`CHANGE_REQUEST_A_003`** | **[대기] → [승인]** | **C 가 3 건 전부 승인.** ① `0x58`/`0x5C` RO — 현재 C wrapper bit 배치 그대로 ② Direct START — `npu_start = INPUT_SRC ? tensor_start : axi_start_pulse`, **두 START 동시 활성 금지** ③ Window **33.333 ms** + `WINDOW_SRC=1` + 640×480 YUYV 30 FPS. **승인일 뿐 A 구현은 미착수.** §22 충족됨 | `docs/from_c/C_TO_A_REPLY_005.md` §4 | **C 승인** |
| 2026-08-27 | `D3_FREEZE_REQUEST_A_002` rev.2 §2.13 | **[대기] → [승인]** | **C 좌표변환식 승인.** `theta_pan_target = theta_pan1 + k_x*(target_x-32)` 등. `theta_pan1` 은 Tracking Controller 의 현재 PT#1 출력 명령이지 별도 센서값이 아님을 명시. 단 `k_x/k_y` 크기·부호와 `LASER_OFFSET_*` 는 **실물 측정 후 확정** | `docs/from_c/C_TO_A_APPROVAL_D3_A002_rev2.md` | **C 승인** |
| 2026-08-27 | (규격 확정) | — | **실제 Event Source 확정.** PS 640×480 YUYV Webcam Frame Difference → **A 소유 PS→PL Event Bridge (미구현)** → C `src_*`. `SENSOR_W=640`/`SENSOR_H=480` 승인. `src_valid` 는 이벤트당 1 cycle, **backpressure 없음** → bridge 쪽 FIFO 필수 | `docs/from_c/C_TO_A_REPLY_005.md` §3 | **C 승인** |
| 2026-08-27 | `handoff/C_EVENT_CONTROL_HANDOFF.md` | v09 | **`src_pol` 극성 표기 정정 (C).** `1=Positive` → **`0=Positive, 1=Negative`**. A RTL/TB 영향 없음 — `c_event_control_top.v:141` 이 `event_pol = src_pol ^ event_cfg[1]` 로 런타임 반전 제공, `tb_top_system_c` 는 tensor→event→tensor 왕복이라 극성 정의 무관. **단 PS→PL bridge 구현 시 여기서 틀리면 두 채널이 통째로 뒤바뀐다** | `PHASE4_VERIFICATION_LOG.md` §13.7 | A · **C 확인 요청** |
| 2026-08-27 | (규격 변경 아님) | — | **`WINDOW_SRC` 기본값은 승인값 1 이 아니라 0 을 유지.** BD 가 `src_*` 를 상수 0 으로 묶고 있어 1 로 두면 Window 가 영영 안 끝나고 Tensor 가 안 나온다. PS→PL bridge 착수 시 1 로 전환. **TB 는 이미 `WINDOW_SRC=1` 로 검증 중** | `tb/integration/tb_top_system_c.v` | A |
| 2026-08-27 | 핀 배치 | **[대기] → [승인]** | **C 가 XDC 7 종 전부 승인.** PAN1 T14 / TILT1 T15 / PAN2 P14 / TILT2 R14 / Laser JD7 U14 (DRIVE 4 SLEW SLOW, **외부 1 kΩ 직렬 보호 필수**) / `laser_arm_hw` SW1 P15 / `emergency_stop_hw` SW3 T16. A 의 `constraints/zybo_z7_20_cfull.xdc` 와 완전 일치. **SW3 는 개발용 논리 E-stop 이고 최종 물리 E-stop 은 NC 로 KY-008 5 V 를 직접 차단해야 한다** | `docs/from_c/C_TO_A_REPLY_005.md` §5.1 | **C 승인** |
| 2026-08-27 | **`A_TO_C_V02_REQUEST_001.md`** | 신규 | **C 잔여 요청서.** RTL 은 더 받을 게 없다. 남은 건 ① `C_TO_A_REPLY_005.md` 커밋 해시 placeholder 정정 ② Servo 축 방향 4 축 ③ 실물 안전 범위 ④ 전원 정격 증빙 ⑤ FOV/baseline/Offset ⑥ KY-008 전류·mW·Class ⑦ `src_pol` 극성 확인. `A_TO_C_V01_REQUEST_001.md` 은 전부 해결돼 이력으로 전환 | 〃 | **C 대기** |
| 2026-08-27 | (미해결 유지) | — | **무표적 오검출은 여전히 미해결이다.** C 통합·타이밍과 무관하다. `model_v03` 그대로이고 AUC 0.2972 다. 현재 방어선은 C `laser_interlock` 의 `LOCK_CONFIRM_UPDATES=3` + Lock/Safe Zone + freshness watchdog 뿐. **C 가 이 기본값들을 안 낮추겠다고 확약했다** | `docs/from_c/C_TO_A_REPLY_005.md` §6 | A · C |

---

## 2026-08-28 — B V04 연속 프레임 검수 · `model_v04` 재학습 요청

| 날짜 | 문서 | 버전 | 변경 | 근거 | 승인 |
|---|---|---|---|---|---|
| 2026-08-28 | `.gitignore` | — | B 비공개 `b_to_a_temporal_sequences_v03_001/` 추적 제외. 파일은 삭제하지 않고 로컬 보존 | B V04 전달조건 | A |
| 2026-08-28 | `B_TO_A_FREEZE_APPROVAL_001.md` / `B_TO_A_V04_RESPONSE_001.md` | 수신본 | B가 보낸 정정 승인서와 Window 회신을 A 루트에 **바이트 그대로** 반영. 서명 문서 임의 수정 없음 | V04 Manifest 문서 SHA-256 / `cmp` | B 원본 |
| 2026-08-28 | `results/b_temporal_v04_verification.md` | 신규 | V04 연속 전달물 검수: NPZ 540/540 SHA·shape·dtype 일치, 6시퀀스 모두 90연속 frame, metadata 12/12·문서 2/2 일치 | A 전수 검증 | A |
| 2026-08-28 | (측정 기록) | — | `model_v03` A INT8 전수: 무표적 score>0 **246/270**, 표적 exact cell **22/270**, 위치오차 median **16 px**, AUC **0.724465** | 위 검증 파일 | A |
| 2026-08-28 | (진단 기록) | — | `SCORE_TH 0..127`, `N 2..20`, `R={0,8,16,24,32}` 탐색. `N<=10` 실용 범위에서 무표적 3개 차단+표적 3개 유지 조합 0. `N=20` 후보는 최대 79 frame 지연 | 위 검증 파일 | A |
| 2026-08-28 | `A_TO_B_V05_RETRAIN_REQUEST_001.md` | 신규 | `model_v04` 재학습 요청. TinyCNN 구조/5936 parameter 동결, V04 540개 외부 Test 격리, 별도 Train/Validation 촬영, 후보 3종, INT8·AUC·FPR·위치·시간축 Gate 합격 기준과 전달물 16종 명시 | `PHASE4_VERIFICATION_LOG.md` §14 | **B 대기** |
| 2026-08-28 | `docs/MONITORING_APP_IMPLEMENTATION_GUIDE.md` | 신규 | 모니터링 앱은 최종 통합 후 착수. PySide6(Qt 6) UI + 카메라/통신/기록 코어 분리, UART Telemetry·Ethernet/Tensor 경로·안전 명령 제한·완료 기준 정의 | 최종 통합 착수 조건 | A |
| 2026-08-28 | `PHASE4_BOARD_TEST_GUIDE.md` | 정정 | §12.4 C-1의 폐기된 `_nortlim` md5 `4014f363...`을 정식 전 기능 `npu_soc_cfull.bit` md5 `0c65413f...`로 교체 | `results/npu_soc_cfull.bit` | A |
| 2026-08-28 | `docs/CHANGE_REQUEST_A_003_c_integration.md` | **[승인]→[구현 완료]** | 변경 1·2 를 A 가 구현. §6 구현 기록 신설 (파일 표, 두 START 배타 강제 근거, VERSION bump 이유, 검증). §0.1 에 "아래 §1.3/§2.2/§2.3/§3.3 은 2026-08-27 시점 기록" 배너 | `PHASE4_VERIFICATION_LOG.md` §15 | A |
| 2026-08-28 | `rtl/integration/npu_axi.v` | — | `0x58 SERVO_POS_STAT` / `0x5C CONTROL_STAT` RO 신설 (입력 포트 2 + rmux case 2). `CTRL[5] HW_START_EN` + 입력 `hw_start` + `npu_start = start_pulse \| hw_start_pulse` | CR A-003 변경 1·2 [C 승인 2026-08-27] | A |
| 2026-08-28 | `npu_axi.v` `VERSION_ID` | `0x4E50_0100` → **`0x4E50_0101`** | 기존 Offset 은 한 비트도 안 바뀌었지만 minor 를 올렸다. "새 ELF + 옛 비트스트림" 조합에서 `0x58` 이 조용히 0 으로 읽히고 Direct START 도 조용히 안 걸리는 것을 STEP 1 에서 잡기 위함 | CR A-003 §6.3. `docs/freeze/D3_FREEZE_REQUEST_A_002.md:173` 정정 근거 | A |
| 2026-08-28 | `rtl/integration/top_system.v` | — | 입력 포트 3 개 추가 (`hw_start`, `servo_pos_stat`, `control_stat`). C 가 없으면 0 으로 묶는다 | 동 | A |
| 2026-08-28 | `rtl/integration/top_system_c.v` | — | `tensor_start → u_a.hw_start` 배선, 등록된 상태값 2 종을 `u_a` 의 0x58/0x5C 로. **C 소유 파일 무수정 (§5.4)** | 동 | A |
| 2026-08-28 | `docs/interface_contract.md` | **v0.4 → v0.5** | §10.2 에 0x58/0x5C, §10.3 에 `HW_START_EN` 과 두 START 배타 규칙, §12.2 구현 상태 갱신, §12.3 버전 승격 근거 | CR A-003 §6 | A |
| 2026-08-28 | 공통 지침 | **v1.5-A1** | §20.1 에 `0x58`/`0x5C` 행과 `CTRL[5] HW_START_EN` 행 추가, `VERSION` 값 갱신, §21 체크리스트 4 항목 `[~]`→`[x]`. **본문 v1.5 는 그대로.** v1.5 가 "0x58 이후는 A 가 이어서 추가한다" 로 위임해 둔 구간이라 minor 를 안 올렸다 | 동 | A (C 승인 근거 `C_TO_A_REPLY_005.md` §4) |
| 2026-08-28 | `docs/CHANGE_REQUEST_A_004_ps_pl_event_bridge.md` | 신규 | PS→PL Event Bridge 용 `0x60 EVENT_IN` (WO) 신설 요청. bit 배치·동작·FIFO 불필요 근거·대안 비교·회신 양식. `WINDOW_SRC` 0→1 을 막고 있는 유일한 항목 | 공통 지침 §22. `C_TO_A_REPLY_005.md` §3 Event Source 확정 | **C 대기** |
| 2026-08-28 | `sw/npu_regs.h` · `npu_driver.[ch]` · `sim/npu_mock.[ch]` | — | Offset 2 + `NPU_CTRL_HW_START_EN` + `NPU_CST_*` 17 + `NPU_SPS_*` 4 + `NPU_IS_*` 8. 드라이버 API 6 개 (`npu_set/get_hw_start_en`, `npu_input_stat`, `npu_control_stat`, `npu_get_servo_pos`, `npu_wait_tensor_ready`, `npu_run_hw_frame`). 목도 같은 계약으로 갱신 | 동 | A |
| 2026-08-28 | `sw/npu_test.c` | `a_soc_v01` → **`a_soc_v02`** | STEP 6 이 타이머 정지 시 조용히 `0 us` 를 찍던 것을 수정 (반복 자동 증가 + tick 0 이면 `[FAIL]` + raw tick 출력 + NPU 기준값을 `CYCLE_CNT` 실측으로 대체). STEP 2 미정의 Offset 시험을 `0x58`→`0x60`. **STEP 7 신설** (어느 비트스트림이 올라갔는지 판별 + `LASER_EN=0` 검사) | §35. `PHASE4_VERIFICATION_LOG.md` §15.7 | A |
| 2026-08-28 | (측정 기록) | — | RTL 회귀 **16 TB × 3 case = 48/48 PASS**. `tb_npu_axi` 84→**106**, `tb_top_system` 17→**27**, `tb_top_system_c` 25→**37**, C 이식본 9 종 **223 유지**. 호스트 `test_driver` 45→**76**, `test_cpu_baseline` **21** | `PHASE4_VERIFICATION_LOG.md` §15.2·§15.3 | A |
| 2026-08-28 | (측정 기록) | — | 배치배선 재측정. A 단독 BD LUT **1468** / FF **1393** / WNS **+1.148**. **+C 전 기능 BD LUT 2326 / FF 2187 / WNS +0.489 MET**. `-nortlim` LUT 2185 / FF 2054 / WNS +0.485. OOC `top_system` +0.819 / `top_system_c` +0.164 | `results/bd_*.rpt` · `top_system*_impl_*.rpt` (전부 2026-08-28 재생성) | A |
| 2026-08-28 | (측정 기록) | — | BD `-cfull` 크리티컬 패스가 **A 자신의 Requantizer 덧셈 체인** (`u_req/sum3_reg[24]`→`q_reg[4]`, 20 단, CARRY4 15) 으로 이동. C 논리·새 read mux·`hw_start` 전부 무관. OOC `top_system_c` 최악 경로는 `s_axi_aresetn`→`arm_sync_reg/R` 로 **논리 1 단·배선 98.5%** 인 OOC 인공물 | `results/bd_timing_cfull.rpt` · `top_system_c_impl_critpath.rpt` | A |
| 2026-08-28 | `results/` 산출물 | 전량 재생성 | `npu_soc.bit` `a0ff6f0d…` / `npu_soc.xsa` `2b897081…` / **`npu_soc_cfull.bit` `a2849669…`** / `npu_soc_cfull.xsa` `ee414d63…` / `npu_soc_cfull_nortlim.bit` `93b04019…` / `.xsa` `192f175d…` / **`npu_test.elf` `6e03dba1…`**. §13.6 md5 는 전부 폐기 | `PHASE4_VERIFICATION_LOG.md` §15.5 | A |
| 2026-08-28 | `rtl/integration/npu_axi.v` | 보강 | **Direct START 인수인계 cycle 동시성 수정.** 무장 해제+START write(`CTRL=0x09`)와 `hw_start` 가 같은 cycle 에 겹치면 `start_pulse`/`hw_start_pulse` 가 둘 다 1 이 됐다. `npu_start` 가 OR 라 이중 추론은 없었지만 HW 프레임 시작 1 건이 흔적 없이 사라졌다. `ps_start_accept` 로 배타성 강제, 진 쪽은 `STATUS.ERROR` | `PHASE4_VERIFICATION_LOG.md` §15.2.1.1 | A |
| 2026-08-28 | `tb/integration/tb_npu_axi.v` | 106 → **120 check** | §19h(PS 승·HW ERROR) / §19i(HW 승·PS ERROR) / §19j(전 구간 `both_cnt=0`) 추가. 내부 `start_pulse`/`hw_start_pulse` 를 따로 세고 `collide_cnt` 로 **충돌이 실제로 만들어졌는지**까지 확인한다. `ps_start_accept` 한 항을 빼고 돌리면 **3/120 불일치** — 시험이 헛돌지 않음을 확인 | 동 | A |
| 2026-08-28 | `docs/integration_manifest.md` | 정정 | §1 버전 블록이 `common_v1.5` / `ifc_v0.4` / "A-003 구현 미착수" 로 남아 있던 것을 `common_v1.5-A1` / `ifc_v0.5` / 구현 완료로 갱신. §4.1·§4.2 수치와 §2.0 지문도 최종 재빌드값으로 교체 | 실측 리포트 | A |
| 2026-08-28 | `docs/PHASE4_BOARD_TEST_GUIDE.md` | 정정 | §0 한 장 요약표의 `VERSION = 0x4e500100` → `0x4e500101`, `[OK] 9줄` → 13줄, STEP 6/7 행 추가. §12 md5 와 타이밍 수치 최종본으로 교체 | 동 | A |
| 2026-08-28 | `docs/TODO_LATER.md` | 정정 | §11 머리말이 "A-003 3 건 전부 승인, A 구현 미착수" 로 남아 있던 것을 "C 승인 → A 구현 완료, `WINDOW_SRC` 만 보류" 로 갱신. CR A-004 링크 추가 | 동 | A |
| 2026-08-28 | `rtl/integration/top_system_c.v` | 정정 | 주석에 화석으로 남아 있던 옛 타이밍 수치(+0.531 / +0.548) 삭제. **수치를 주석에 안 적고 리포트 경로만 가리키게 바꿨다** — 재빌드마다 바뀌는데 주석은 안 따라오기 때문 | 동 | A |
| 2026-08-28 | (정정) | — | FF 증분 설명 산술 오류. `2+64-15 = 51` 인데 실측은 `+53` 이었다. 누락분 2 개를 찾았다 — `runtime_limits_active_q` / `runtime_limit_fault_q` 는 `c_event_control_top.v:305-306` 의 `control_stat` 에서만 쓰여서 v09 BD 에서는 통째로 죽어 있었다. `2 + 32 + 17 + 2 = 53` 으로 **정확히 일치** | `PHASE4_VERIFICATION_LOG.md` §15.4.1 | A |
| 2026-08-28 | `docs/CHANGE_REQUEST_A_004_ps_pl_event_bridge.md` | 보강 | §3.1 신설 — `0x60` 은 지금 "미정의 Offset" 시험 주소다. `0x60 EVENT_IN` 구현 시 `tb_npu_axi` `UNKNOWN` 과 `npu_test.c` STEP 2 를 **`0x64`** 로 같이 옮겨야 한다. §5.1 구현 체크리스트 0 번에 배치. 두 소스에도 경고 주석 삽입 | §22 | **C 대기** |
| 2026-08-28 | (측정 기록) | 최종 | 전량 재빌드 5 종 rc=0 + ELF. A 단독 BD LUT **1462** / FF **1393** / WNS **+1.136**. **+C 전 기능 LUT 2320 / FF 2187 / WNS +0.732 MET**. `-nortlim` 2162 / 2054 / +0.745. OOC `top_system` +0.662 / `top_system_c` +0.155. BD `-cfull` 최악 경로는 C Servo PWM 스케일러(4 단, DSP48E1 1). **`hw_start`/`servo_pos_stat`/`control_stat`/`rdata_r` 는 타이밍 리포트에 0 회 등장** | `results/*.rpt` (2026-08-28 12:2x~12:35) | A |
| 2026-08-28 | `results/` 산출물 | 최종 재생성 | `npu_soc.bit` `a4b3c510…` / `.xsa` `e36274f2…` / **`npu_soc_cfull.bit` `7209bd3f…`** / `.xsa` `f21ff965…` / `_nortlim.bit` `658507e7…` / `.xsa` `ca54d17c…` / **`npu_test.elf` `1776134b…`**. 08-28 오전 판(`a0ff6f0d…` / `a2849669…` / `6e03dba1…`)은 폐기 | `PHASE4_VERIFICATION_LOG.md` §15.5 | A |
| 2026-08-28 | (보드 실측) | — | **STEP 6 보드 1 차 시험 FAIL.** `tick/sec=333333343` 은 정상인데 INT8/FP32 구간 tick 이 둘 다 **0**, 최종 FAIL 2 건. STEP 1~5 와 CPU 결과 정합성은 PASS. **시뮬·호스트·배치배선이 전부 통과한 뒤 보드에서만 나온 첫 실패다** | `docs/STEP6_SDT_TIMER_FIX_GUIDE.md` · `PHASE4_VERIFICATION_LOG.md` §16.1 | A |
| 2026-08-28 | (원인 규명) | — | SDT 의 `XTime_GetTime()` 은 Global Timer Counter **read 전용**이고 enable 은 `globaltimer_sleep_zynq.c:74` `static XGlobalTimer_Start()` 가 한다. 그 유일한 호출자는 sleep 경로(`XGlobalTimer_ModifyInterval`)이고, 그걸 거는 `XilSleepTimer_Init` 은 `xiltimer.c` 의 constructor `xtimerinit()` 이 부른다. 옛 ELF 는 `XTime_GetTime` 만 참조해 **`xiltimer.o` 자체가 링크되지 않았다** | 동 §16.2 | A |
| 2026-08-28 | (정정) | — | 검증로그 §15.5 의 **"링크에 `-lxiltimer` 가 들어간다 → STEP 6 타이머 경로가 SDT 쪽이라는 뜻이다" 는 틀린 추론이었다.** 삭제하고 경고로 교체. 정적 라이브러리는 참조된 심볼이 든 `.o` 만 끌어온다. **라이브러리 링크 여부로 기능 동작을 추론하지 마라. `nm` 으로 확인해라** | 동 §15.5 · §16.2 | A |
| 2026-08-28 | `sw/npu_test.c` | 수정 | STEP 6 SDT Global Timer 3 건. (1) `#include "sleep.h"` (2) 측정 직전 `#ifdef SDT` → **`usleep(1)`** 1 회 — Timer 를 켜고 동시에 `xiltimer.o` 링크를 강제한다 (3) 첫 측정 `dt==0` 이면 반복을 **안 늘리고** 즉시 FAIL. 초판은 tick 0 에도 4096 회까지 올라가 보드가 멈춘 것처럼 보였다. **RTL·Register Map·XSA·Bitstream 무변경, C 소유 파일 무변경, §22 대상 아님** | 동 §16.3 | A |
| 2026-08-28 | (대조실험) | — | `usleep(1);` **한 줄만** 주석 처리하고 동일 스크립트로 재빌드: `usleep`/`XilTimer_Sleep`/`xtimerinit` **심볼 3 개 전부 소멸**, `.init_array` 2 칸 → **1 칸**, text 72849 → 72561, md5 `1121dd87…`. `XGlobalTimer_ModifyInterval` 은 **두 빌드 모두 존재** — 심볼이 있다고 도는 게 아니라는 증거 | 동 §16.4 | A |
| 2026-08-28 | `results/npu_test.elf` | 재생성 | 227,724 / `1776134b…` → **232,960 / `2e19eb010604fcff978f5944b2f33fcb`**. `.init_array` 에 `xtimerinit`(`0x0010358c`) 추가 확인. **같은 소스로 3 회 빌드 md5 3 회 동일**(재현성). `.bit`/`.xsa` 는 12:3x 판 그대로 — **`.elf` 만 새것이다** | 동 §16.5 | A |
| 2026-08-28 | `docs/PHASE4_VERIFICATION_LOG.md` | **§16 신설** | 보드 1 차 FAIL·원인·수정·대조실험·새 지문. §15.5 정정, §15.6 보드 상태 갱신, §15.7.1 tick 0 정책 갱신 | 동 | A |
| 2026-08-28 | `docs/PHASE4_BOARD_TEST_GUIDE.md` | 갱신 | §0 요약표에 1 차 FAIL 행, §6.6 전면 개정 (`nm`/`objdump` 진단 절차 + `-lxiltimer` 착각 경고), ELF md5 3 곳 교체. **STEP 6 에서 오래 멈춰 있으면 옛 ELF** 라는 판별 기준 추가 | 동 §16 | A |
| 2026-08-28 | `docs/integration_manifest.md` · `handoff/A_NPU_HANDOFF.md` | 갱신 | ELF 지문 교체, `A_SW = a_sw_v03` → **`a_sw_v04`** | 동 | A |
| 2026-08-28 | (미해결) | — | **보드 재시험은 아직 안 했다.** PS CPU INT8/FP32 실측 us 는 여전히 없다. `results/board_uart_log.txt` 도 2026-08-24 v01 dummy 시절 파일 그대로다. 1 차 FAIL 의 **원본 UART 캡처가 저장소에 없어** §16.1 은 지시서에 적힌 증상을 옮긴 것이다. 로그를 만들어 채우지 않았다 (§35) | 동 §16.6 | A |
| 2026-08-30 | (수신·검증) | — | **B `model_v04_demo_masked_radius1_x1` 승인 후보 검수.** delivery ZIP `9fb9559e…20f4a` / checkpoint `578d3aaa…436a96` / 승인서 `aaae4419…66a78` **3/3 일치**. `approval/manifest.sha256` **31/31 OK**, 승인서 §5 재동결 SHA 로컬 대조분 **7/7**, ZIP payload ↔ `B_MODEL_HANDOFF` 선언 SHA **24/24** | `PHASE4_VERIFICATION_LOG.md` §17.1 | A |
| 2026-08-30 | `weights/` · `test_vectors/` | v03 → **v04** | INT8 weight 4 종 + `requant_M.mem` + `scales.json` 교체, `case00/01/02` 각 6 파일 교체, flat 동기화, 승인 checkpoint 를 `weights/tiny_cnn_fp32_model_v04_demo_masked_radius1_x1.pt` 로 배치. `pack_weights` → `gen_requant_tv` → `gen_test_tensor_c` → `gen_int8_weights_c` → `dump_fp32_weights` 재생성. Multiplier `38226/58818/28102/22985` → **`36020/93889/32112/26845`** | 동 §17.2·§17.3 | A |
| 2026-08-30 | (규격 변경 아님) | — | **골든 값 교체.** case00 `x=36 y=28 score=43` / case01 `x=4 y=4 score=101` / case02 `x=4 y=4 score=0 valid=0`. **`model_v03` 의 `score=8` 은 폐기.** `x`/`y`/`cycle`(125845) 은 v03 과 같아서 **`score` 만 보면 된다** | 동 §17.5 | A |
| 2026-08-30 | (인터페이스) | **무변경** | Register Map `0x00`~`0x5C` **한 비트도 안 바뀜**. `VERSION 0x4E50_0101` 유지, `SCORE_TH=0` 유지, Input `64x64x2` CHW / OIHW / Q24 ties-away / `x=cell*8+4` 전부 동일. **RTL·TB 무수정** (`find rtl tb -name '*.v' -newermt '2026-08-30'` = 0 건), C 소유 8 종 md5 그대로, `npu_mock.c` 도 안 고쳤다 (§5.4·§22 대상 아님) | 동 §17.2 | A |
| 2026-08-30 | (독립 검증) | — | **A 가 B 를 믿지 않고 직접 계산했다.** (1) FP32 checkpoint 를 `w/weight_scale` ties-away 양자화해 INT8 `.mem` 과 전수 대조 → **5936/5936 bit-exact**, `weight_scale` = `max\|w\|/127` 4/4 일치. (2) Python 정수추론으로 Golden 재현 → **12/12 layer 파일 bit-exact + `result_xy` 3/3 일치** | 동 §17.4 | A |
| 2026-08-30 | (측정 기록) | — | RTL 회귀 **16 TB × 3 case = 48/48 PASS, `[FAIL]` 0 줄, exit 3/3 = 0**. `tb_npu_axi` **120** / `tb_top_system` **27** / `tb_top_system_c` **37** / C 이식본 9 종 **223** 전부 유지. `tb_top_system_c` FRAME 1/2 가 C Event Stream(evt=1485)에서 `X=36 Y=28 score=43` 재현 | 동 §17.5 | A |
| 2026-08-30 | (측정 기록) | — | 호스트 `test_driver` **76 check** / `test_cpu_baseline` **21 check** / `make arm` PASS. CPU INT8 이 3 케이스 전부 Golden 과 정확히 일치 | 동 §17.6 | A |
| 2026-08-30 | (측정 기록) | — | Vivado **7 종 rc=0 · `^ERROR:` 0 줄 · 6 개 타이밍 리포트 전부 MET**. A 단독 BD LUT **1465** / FF **1393** / WNS **+1.203**. **+C 전 기능 LUT 2324 / FF 2188 / WNS +0.618 MET**. `-nortlim` 2164 / 2055 / +0.929. OOC `npu_core` 573/278/+0.752, `top_system` 1085/851/+1.059, `top_system_c` 1975/1693/+0.197. **BRAM·DSP 는 한 개도 안 움직였다** — Weight ROM 구조가 같다는 증거 | `results/*.rpt` (2026-08-30 01:3x~01:44) · 동 §17.7 | A |
| 2026-08-30 | `results/` 산출물 | 전량 재생성 | `npu_soc.bit` **`a54587d6…`** / `.xsa` `f4dff115…` / **`npu_soc_cfull.bit` `b6119c04…`** / `.xsa` `5b62fa40…` / `_nortlim.bit` `f83ac915…` / `.xsa` `e19ae7d1…` / **`npu_test.elf` `833eb0fb…`**. §16 판(`a4b3c510…`/`7209bd3f…`/`2e19eb01…`)은 전부 폐기. **이번엔 `.bit` 과 `.elf` 가 둘 다 바뀌었다** — weight 는 BRAM INIT 로, 기대값은 `test_tensor.h` 로 들어간다 | 동 §17.8 | A |
| 2026-08-30 | (확인) | — | **STEP 6 SDT Global Timer 수정(§16)이 새 ELF 에도 살아 있다.** `nm` 에 `usleep`(`00102dfc`) / `xtimerinit`(`0010358c`) 존재, `.init_array` **2 칸** (`d9041000 8c351000`). 새 기대값도 코드에 박혔다 (`mov r3, #43 @ 0x2b`) | 동 §17.8.1 | A |
| 2026-08-30 | **`docs/RUNTIME_COLOR_MASK_BLOCKER.md`** | **신설** | **`model_v04_demo` 는 PS Color Mask 전처리(`color_masked_event_v02_radius1`)를 요구하는데 그 런타임 코드가 저장소에 없다.** `grep -rniE "color_mask\|hsv\|blue\|radius1" sw/ rtl/ tb/ tools/ sim/` = **0 hit**. runbook §7.1 이 정한 Live 4 파일 전부 부재. **C 의 하드웨어 Event 경로(`src_x/y/pol`)에는 색 정보가 없어 원리적으로 불가.** 단 **CR A-004 는 필요 없다** (`INPUT_SRC=0` 경로) | 동 §17.11 | A |
| 2026-08-30 | (경고) | — | **무표적 FPR `0.0000` 을 CNN 성능으로 읽지 마라.** Color Gate 가 표적을 못 찾으면 Tensor 가 통째로 0 이 되어 score 도 0 이 된다. **전처리가 만든 값이다.** 무표적 599 개 score min/max 가 둘 다 `0` 인 것이 그 증거다. `d=7`(56 px) 표본도 2 개 있다 | 동 §17.10.1 · `e4_e2_radius1_x1_score_th_calibration.json` | A |
| 2026-08-30 | `_v03_backup_uncommitted/` | 신설 | **v03 weight/test_vector 바이트는 커밋된 적이 없었다** (`HEAD` = `model_v01_dummy`). 덮어쓰기 전 46 파일 백업. `.gitignore` §11 로 추적 제외. **파일은 지우지 않는다** | 동 §17.3.1 | A |
| 2026-08-30 | `tools/dump_fp32_weights.py` | 기본 경로 변경 | `tiny_cnn_fp32_model_v03.pt` → `tiny_cnn_fp32_model_v04_demo_masked_radius1_x1.pt`. v03 `.pt` 는 지우지 않고 남겼다 | 동 §17.3 | A |
| 2026-08-30 | `docs/00_DOCUMENT_INDEX.md` | 정정 | `interface_contract.md` 버전이 **v0.4 로 화석화**돼 있던 것을 실제값 **v0.5** 로 정정. `RUNTIME_COLOR_MASK_BLOCKER.md` 와 `runbooks/ONE_DAY_BLUE_TARGET_DEMO_RUNBOOK.md` 행 신설 | 실제 문서 머리말 | A |
| 2026-08-30 | 문서 일괄 | 갱신 | 검증로그 **§17 신설** (+ §11.7 에 폐기 표시), 보드가이드(골든 `score=43`·md5·타이밍·§9 한계·§11 절차), `integration_manifest`(§1 버전·§2.0 지문·§4 수치), `TEAM_ROLE_PLAN`(B 진척), `TODO_LATER`(§3 해소 표시 + **§12 신설**), `handoff`(A_SW `v04`→`v05`, 모델 버전 블록), `sw/README`, runbook, 개발 지침(§1·§4·§5·§7 회귀 주의사항 7 건) | — | A |
| 2026-08-30 | (미해결) | — | **보드 재시험은 여전히 안 했다.** 이번엔 `.bit` 과 `.elf` 를 둘 다 새로 내려야 한다. PS CPU INT8/FP32 실측 us 없음. `results/board_uart_log.txt` 는 아직 2026-08-24 v01 dummy 파일. **B 최종 포장본 미수신** (payload SHA 대조표 §17.9). **Live Runtime 경로 미착수** | 동 §17.12 | A |
| 2026-08-30 | (B 통보) | — | **B 파트 COMPLETE.** Final ZIP `b_deliver_v04_demo_masked_radius1_x1_final.zip` SHA `1f3034c16214b087798e945bff2c1ad157be496191524637dc159399e7a4b210`, final commit `92e5d7d50b03cc73c31adc5639b4920870f1bb5d`, payload 는 A 통합본과 전부 일치, A 재빌드 불필요. **위 값은 전부 B 선언이다** — A 는 최종 ZIP 파일을 수령하지 않았다 (저장소·`~/Downloads` 전수 탐색 0 건). §35 대로 "A 검증"으로 승격시키지 않았다 | `PHASE4_VERIFICATION_LOG.md` §17.9.0 | A |
| 2026-08-30 | (판정) | — | **RTL·Vivado 재빌드 안 함.** 사용자 판정. 근거는 payload 동일성인데 그건 B 선언이므로, 최종 ZIP 을 받으면 §17.9.1 표로 대조해야 확정된다. **다르면 통합 결과를 확정하지 말고 즉시 보고** | 동 §17.9.0 | A |
| 2026-08-30 | (미수령) | — | **B 가 COMPLETE 여도 `preprocess/color_masked_event.py` 는 A 손에 없다.** 승인서 `A_TO_B_V06_E4_DEMO_FINAL_APPROVAL_001.md` §6 이 최종 패키지에 넣기로 한 파일이고 승인본 ZIP 에는 없었다. **"B COMPLETE" ≠ "Live 경로 bit-exact 확정 가능"** | 동 §17.9.2 · `RUNTIME_COLOR_MASK_BLOCKER.md` | A |
| 2026-08-30 | `.gitignore` | **§12 추가** | `b_approval_v06_e4_radius1/` 추적 제외. `per_frame.csv`(261 KB)·`e4_e2_radius1_x1_split.json`(473 KB) 이 B 비공개 데이터셋 경로(`ai/v06_masked_radius1_private/…`)를 물고 있어 A 저장소에 넣을 이유가 없다. **파일은 지우지 않는다.** 인용 수치는 검증로그 §17.10 에 경로와 함께 옮겨 뒀다 | 사용자 지시 2026-08-30 | A |
| 2026-08-30 | `results/board_uart_log.txt` | 보존 이동 | v01 dummy 기록을 `results/board_uart_log_v01_2026-08-24.txt` 로 옮겼다. 새 실측 로그가 들어올 자리를 비운다. **삭제가 아니라 이동이다** | `PHASE4_VERIFICATION_LOG.md` §10 (원본 기록) | A |
| 2026-08-30 | 문서 일괄 (B COMPLETE 반영) | 갱신 | 검증로그 **§17.9 개편**(17.9.0 B 통보값 / 17.9.1 대조표 / 17.9.2 미수령 전처리) + §17.12 표, `integration_manifest`(`B_STATUS`·`B_MISSING` 신설, `B_PENDING` 폐지), `TEAM_ROLE_PLAN`(B 진척 `[~]`→`[x]` + 통보 블록), `TODO_LATER`(§12.1 개편 + §12.1.1 신설, `§17.8`→`§17.9.1` 상호참조 정정), 개발 지침(§1 항목 9, §4 B COMPLETE 항목 신설, 대기 중 B/A 블록, §7 회귀 주의사항 3 건 추가) | — | A |
| 2026-08-30 | (수신·검증) | — | **B 최종 ZIP 수령. A 가 직접 검증했다.** `b_deliver_v04_demo_masked_radius1_x1_final.zip` (77,374 B) SHA-256 `1f3034c1…a4b210` **A 재계산 일치**, sidecar `.sha256` 일치, `unzip -t` `No errors detected`, 내부 `manifest.sha256` **34/34 OK 0 FAILED**, ZIP 35 파일. **payload ↔ A 통합본 `cmp` 바이트 비교 25/25 DIFF 0** (weights 6 + case00/01/02 각 6 + checkpoint 1), flat 6/6. 앞선 08-30 기록의 "B 선언" 표기를 **A 검증 완료로 승격**했다 | `PHASE4_VERIFICATION_LOG.md` §17.9.0 | A |
| 2026-08-30 | (정정) | — | **commit hash 두 개는 모순이 아니다.** manifest 의 `b_repo_commit` 은 `1d4421b3…`(payload 커밋), 통보받은 final commit 은 `92e5d7d5…`(ZIP 을 기록한 다음 커밋). manifest 의 `b_repo_commit_meaning` 이 그렇게 적어 놨다. `92e5d7d5` 문자열은 패키지 안에 없어(`grep` 0 hit) **A 검증 대상이 아니다** | 동 §17.9.0.1 | A |
| 2026-08-30 | (수신) | — | **전처리 원본 수령.** `preprocess/color_masked_event.py` `c02d6993…f0c2` (442 줄) + `color_masked_event_v02_radius1.json` `f6533bc7…7036`. JSON SHA 는 승인서 §5 재동결값과 일치. `tools/live_demo/` 로 사본 배치. **단 `build_v06_dataset.py` / `color_presence_gate.py` / `dataset.py` 는 안 왔다** — B 원본을 그대로 import 할 수 없는 이유다 | 동 §17.9.2 · §18.3 | A |
| 2026-08-30 | **Live Runtime 경로** | **신설** | `tools/live_demo/{camera_sender,protocol,color_mask,event_tensor}.py` + `sw/{live_tracker.c,live_protocol.h}` + 시험 3 종. 합 **1,819 줄**. **`INPUT_SRC=0` + PS-managed START** 경로라 **Register Map 0 비트 변경**, §22 CR 대상 아님, **CR A-004 무관**. NPU 결과는 RTL 안에서 C 제어부로 직행하므로 (`top_system_c.v:329-331`) **PS 는 Servo/Laser 를 안 건드린다.** RTL·TB·`npu_test.c` 무수정 | 동 **§18** · `docs/LIVE_RUNTIME_GUIDE.md` | A |
| 2026-08-30 | (측정 기록) | — | Live 호스트 회귀 **90 check PASS** (`cd sw && make live` rc=0): `test_live_protocol` C **34** + `test_protocol.py` **41** + `test_live_host.sh` 종단 **15**. C 와 Python 시험파일에 **같은 Frame 바이트열**을 박아 한쪽만 고치면 깨지게 했다. `crc32("123456789")=0xcbf43926` (IEEE 802.3 표준값) 양쪽 통과. 기존 `make test` 76 / `make cpu` 21 / `make arm` 영향 없음 | 동 §18.4 | A |
| 2026-08-30 | (측정 기록) | — | 전처리 실동작 확인 (합성 파란 표적, scratchpad venv `opencv 5.0.0`). 표적색 HSV `[110 233 230]` Gate 통과, `build_mask` radius 0 → 32 화소 / radius 1 → **52 화소** (dilate 동작), Tensor nonzero 43 **max 80** — §18.3.2 의 칸 최댓값 예측(10×8=80)과 일치. `apply_mask` 후 Mask 밖 전부 0. **무표적: nonzero 4096 → 0** — §17.10.1 FPR `0.0000` 경고의 실물 증거 | 동 §18.5·§18.5.1 | A |
| 2026-08-30 | `results/live_tracker.elf` | 신규 | 144,308 B / md5 **`cb23a4d4306c669d428663d4a8356ed7`** / sha256 `4e23626e…09b33` / text 28,001. **같은 소스 3 회 빌드 md5 3 회 동일.** `results/npu_test.elf` 는 `833eb0fb…` **그대로** (빌드 전후 대조). `.bit` 은 `npu_soc_cfull.bit` `b6119c04…` 공용 — **Live 때문에 비트스트림을 다시 굽지 않았다** | 동 §18.6 | A |
| 2026-08-30 | `sw/Makefile` · `sw/build_vitis_unified.py` | 수정 | Makefile 에 `live` / `live-host` 타깃 신설, `arm` 에 `live_tracker.c` 추가, `all` 에 `live` 추가. Vitis 스크립트에 **`NPU_APP`** 환경변수로 App 선택 (`npu_test` 기본 / `live_tracker`), 워크스페이스를 `build/vitis_ws_live_tracker/` 로 분리해 서로 안 지우게 했다 | 동 §18.1 | A |
| 2026-08-30 | (한계 명시) | — | **`event_tensor.py` 와 `color_mask.hsv_gate_mask()` 는 A 재구성이고 bit-exact 증거가 없다.** B 가 `build_v06_dataset.py` / `color_presence_gate.py` 를 안 줬다. Tensor 생성 근거는 규격 §7.1·§7.4 + `case00` 실측 역산(640×480 → 칸당 10×7.5 → 칸 최댓값 75~80, 실측 56 이 그 안). **`--diff-threshold` 는 역산 불가라 CLI 인자로 뺐고 기본 12 는 A 가 고른 값이다.** Golden 재현이 목적이면 `--replay-hex` 를 쓴다 — 재구성 코드를 안 탄다 | 동 §18.3 · `LIVE_RUNTIME_GUIDE.md` §6 | A |
| 2026-08-30 | `docs/LIVE_RUNTIME_GUIDE.md` | **신설** | 실시간 시연 운용 정본. 경로 그림 · 파일 출처표(B 원본/A 재구성) · 준비(§3, cv2 venv 안내) · **시험 1~8 순서와 기대값** · 호스트 회귀 · 한계 6 건 · 성능 · 미실시 목록. `RUNTIME_COLOR_MASK_BLOCKER.md` 는 §0.0 에 해소 표시하고 원인 분석 정본으로 유지 | — | A |
| 2026-08-30 | 문서 일괄 (Live 반영) | 갱신 | 검증로그 **§18 신설** + §17.9 승격 + §17.12 표, `RUNTIME_COLOR_MASK_BLOCKER`(§0.0 신설·§3.2·§4 이력 표시), 보드가이드 **§12.0.1 신설**(자체시험 → Live 다리), `integration_manifest`(`B_PREPROCESS_SRC`·**`A_LIVE`** 신설, `A_PENDING` 갱신), `TODO_LATER`(§12.1 닫음·§12.1.1 수령·§12.2 완료), `TEAM_ROLE_PLAN`(B 검증값), `00_DOCUMENT_INDEX`(`LIVE_RUNTIME_GUIDE` 행 신설), `sw/README`(ELF 2 개 구분표·`make live`·`NPU_APP`), 개발 지침(§1 항목 13·14, §4 2 건, 대기 중 B/A, **§7 회귀 주의사항 5 건 교체**), `make_dist.sh`. dist 23 → **24** 파일 | — | A |
| 2026-08-30 | (미해결) | — | **Live 시험 1~8 은 한 줄도 실측 안 했다.** 보드 자체시험 STEP 1~7 도 여전히 미실시. PS CPU INT8/FP32 us 없음. `results/board_uart_log.txt` 는 비어 있다(v01 파일은 `board_uart_log_v01_2026-08-24.txt` 로 보존 이동). 카메라 실물·파란 마커·조명 미확보, `--diff-threshold` 실측 튜닝 미실시, Servo 축 방향·KY-008 증빙 **[C 대기]**, `--baud 921600` 미실측 | 동 §18.8 · `LIVE_RUNTIME_GUIDE.md` §8 | A |
