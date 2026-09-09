# Phase 1~3 계획 대비 검증 결과

> **검증일:** 2026-08-22  
> **검증 대상:** A 담당 Phase 1~3 구현 및 `NPU_DEVELOPMENT_PLAN.md` 준수 여부  
> **검증 방식:** 정본 문서 대조, 산출물 존재 확인, 현재 소스 기준 테스트 재실행, Vivado 결과 보고서 대조  
> **코드 변경:** 없음

---

## 1. 최종 결론

**A 담당의 보드 없이 가능한 Phase 1~3 구현 범위에서는 크리티컬한 코드 문제가 발견되지 않았다.**

- Phase 1 NPU Core RTL과 Python 정수 Golden 간 bit-exact 검증 통과
- Phase 2 AXI4-Lite 및 SoC end-to-end 검증 통과
- Phase 2 Bitstream/XSA와 100 MHz Timing 결과 확인
- Phase 3 PS 드라이버 호스트 검증 및 ARM 크로스컴파일 통과
- Phase 3 C 모듈 자리표시자 포함 통합 Timing 확인

다만 이것은 **전체 프로젝트 완료**를 뜻하지 않는다. 실제 B 학습 산출물, 실제 C Event/Tracking/Pan-Tilt 모듈, 보드 실동작 및 Closed-loop Tracking 검증은 남아 있다.

현재 상태를 가장 정확하게 표현하면 다음과 같다.

> **A 담당 Phase 1~3 보드리스 개발 완료. B/C 실제 산출물 및 보드 통합 대기.**

---

## 2. 판정 요약

| 구분 | 판정 | 설명 |
|---|---|---|
| Phase 1 — NPU Core | **A 범위 완료 / Gate A 대기** | RTL 기능은 검증됐지만 임시 Weight/Golden을 사용했으므로 실제 학습 모델 기준 최종 Gate는 아님 |
| Phase 2 — AXI/SoC | **완료** | AXI·SoC TB, Bitstream, XSA, 리소스 및 100 MHz Timing 확인 |
| Phase 3 — PS SW/사전통합 | **보고서 정의 범위 완료** | PS 소프트웨어와 C 규모 자리표시자 사전통합 완료. 실제 C 제어 모듈 통합은 아님 |
| 개발계획서 전체 MVP | **미완료** | 실제 Event 입력, Closed-loop Tracking, CPU/NPU 비교, 보드 시연 등이 남음 |

---

## 3. 실제 재실행 검증 결과

### 3.1 RTL 전체 회귀

실행 명령:

```bash
./sim/run_sim.sh
```

| Testbench | 결과 |
|---|---|
| `tb_npu_requant` | **PASS** — 3,150 case 전부 일치 |
| `tb_npu_pe` | **PASS** — 300 MAC 및 clr/en 동작 일치 |
| `tb_npu_conv_dense` | **PASS** — Conv1 8,192 byte 전수 일치 |
| `tb_npu_full` | **PASS** — Conv1~4 및 Argmax Golden 완전 일치 |
| `tb_npu_axi` | **PASS** — AXI Register 84 check |
| `tb_top_system` | **PASS** — PS/AXI 경로와 C 직결 경로 17 check |

주요 결과:

```text
target_x     = 52
target_y     = 28
target_score = 127
latency      = 125,845 cycle = 1.258 ms @100 MHz
```

실행 로그:

- `build/xsim_tb_npu_requant.log`
- `build/xsim_tb_npu_pe.log`
- `build/xsim_tb_npu_conv_dense.log`
- `build/xsim_tb_npu_full.log`
- `build/xsim_tb_npu_axi.log`
- `build/xsim_tb_top_system.log`

### 3.2 PS 드라이버 검증

실행 명령:

```bash
cd sw
make test
make arm
```

결과:

| 항목 | 결과 |
|---|---|
| 호스트 Mock 드라이버 시험 | **PASS** — 45 check 전부 일치 |
| Cortex-A9 크로스컴파일 | **PASS** — 컴파일 오류 및 경고 없음 |
| 연속 프레임 | **PASS** — 32회 반복 |
| DONE 폴링/Sticky 처리 | **PASS** |
| AXI 입력 byte 순서 | **PASS** — 8,192 byte 전수 비교 |
| Pan/Tilt 2 헤드 Register 독립성 | **PASS** |

### 3.3 FPGA 산출물 및 Timing

다음 산출물이 존재하고 비어 있지 않은 것을 확인했다.

- `results/npu_soc.bit`
- `results/npu_soc.xsa`
- `results/npu_soc_cstub.bit`
- `results/npu_test.elf`
- `results/bd_util.rpt`
- `results/bd_timing.rpt`
- `results/bd_util_cstub.rpt`
- `results/bd_timing_cstub.rpt`

Vivado 보고서 대조 결과:

| 대상 | LUT | FF | BRAM | DSP | WNS | 판정 |
|---|---:|---:|---:|---:|---:|---|
| A 단독 전체 시스템 | 1,441 | 1,392 | 8 | 12 | +0.782 ns | **100 MHz MET** |
| C 자리표시자 포함 | 1,785 | 1,565 | 8 | 12 | +1.121 ns | **100 MHz MET** |

Vivado 배치배선은 이번 검증에서 다시 실행하지 않았다. 대신 관련 RTL·제약·Weight·빌드 스크립트가 기존 Bitstream 및 Timing 보고서보다 오래된 것을 확인하여, 보고서가 현재 입력보다 뒤에 생성된 결과임을 확인했다.

---

## 4. Phase별 계획 대조

### 4.1 Phase 1 — Dense INT8 NPU Core

확인된 항목:

- 8 PE Dense INT8 데이터패스 구현
- Activation Buffer 및 Weight ROM 구현
- Conv1~4 Layer Sequencer 구현
- INT32 MAC, Requantize, ReLU/Clamp 구현
- Argmax를 통한 `(x, y)` 좌표 출력
- Cycle Counter 구현
- 단위 → 레이어 → 전체 NPU 순서 검증
- 100 MHz Timing 및 리소스 보고서 확보

판정:

> **A의 NPU RTL 구현 범위는 완료됐다.**

제한 사항:

- 현재 검증은 A가 만든 임시 Weight와 Python 정수 Golden 기준이다.
- 실제 B 학습 Weight, Quantization Parameter 및 실제 모델 Accuracy는 검증하지 못했다.
- 계획서 Gate A가 요구하는 실제 Integer Golden과 최소 3개 Test Vector는 아직 없다.
- 따라서 `a_npu_v01` 구조 검증은 완료됐지만 실제 모델을 적용한 최종 회귀는 남아 있다.

### 4.2 Phase 2 — AXI4-Lite 및 SoC 통합

확인된 항목:

- `rtl/integration/npu_axi.v` 구현
- `rtl/integration/top_system.v` 구현
- AXI Register 84 check 통과
- PS/AXI 입력과 C 직결 입력 경로 end-to-end 검증
- PS7 + SmartConnect + NPU Block Design 생성
- Bitstream 및 XSA 생성
- 전체 시스템 100 MHz Timing 충족
- XSA Base Address `0x40000000`, IRQ 61과 소프트웨어 상수 일치

판정:

> **Phase 2의 A 담당 기술 범위는 완료됐다.**

남은 의존성:

- AXI Register Bit Field 및 Pan/Tilt 좌표 변환에 대한 C 승인
- 실제 C Event Accumulator 연결
- 실제 B Weight 적용 회귀
- 실보드에서 AXI 및 NPU 동작 확인

### 4.3 Phase 3 — PS 소프트웨어 및 C 통합 사전검증

확인된 항목:

- Xilinx BSP와 분리된 순수 C99 NPU 드라이버
- 실제 RTL 계약을 모사하는 호스트 Mock
- 드라이버 45 check 통과
- ARM Cortex-A9 크로스컴파일 통과
- Vitis ELF 산출물 존재
- XSA 주소 및 IRQ 번호 대조
- 보드 자체시험 STEP 1~5 코드 준비
- C 규모 자리표시자 포함 배치배선 및 Timing 확인

판정:

> **Phase 3 보고서가 정의한 “보드 없이 A가 할 수 있는 범위”는 완료됐다.**

중요한 범위 제한:

- `rtl/integration/c_module_stub.v`는 실제 C 설계가 아니다.
- 자리표시자 Timing 통과는 실제 C 모듈의 기능과 Timing을 보장하지 않는다.
- 실제 Event Accumulator, Tracking Controller, Servo PWM, Laser Interlock는 C 산출물로 교체 후 다시 검증해야 한다.

---

## 5. 크리티컬 문제 및 남은 리스크

### 5.1 현재 구현에서 발견된 크리티컬 문제

**없음.**

현재 재실행 가능한 RTL 및 소프트웨어 검증 범위에서는 기능 실패, Golden 불일치, AXI 계약 오류 또는 Timing 실패가 발견되지 않았다.

### 5.2 최종 통합 전에 반드시 해소할 항목

| 우선순위 | 항목 | 영향 |
|---:|---|---|
| 1 | B 실제 학습 Weight/Golden/Test Vector 수령 및 회귀 | 임시 데이터가 아닌 실제 모델의 bit-exact 동작 확정 |
| 2 | C 실제 Event/Tracking/Pan-Tilt RTL 통합 | 자리표시자를 실제 제어 로직으로 교체 |
| 3 | B/C Interface Freeze 승인 | CHW, Argmax, `target_valid`, Register 방향 및 좌표 변환 확정 |
| 4 | 실보드 STEP 1~5 검증 | Bitstream, AXI, Weight 초기화 및 실제 Latency 확인 |
| 5 | Closed-loop Tracking 및 안전 검증 | PT#1/PT#2 좌표 변환, SAFE_LIMIT2, Laser Interlock 확인 |

이 항목들은 현재 A 코드에서 발견된 버그가 아니라 **외부 산출물 및 실제 하드웨어를 붙여야만 닫을 수 있는 통합 리스크**다.

### 5.3 후순위 제한 사항

- PS IRQ 61 인터럽트 핸들러 미구현: 현재는 DONE 폴링으로 동작 가능
- Event Window 연속 스트리밍 미구현: 현재 추론 중 다음 프레임 적재 불가
- Sparse/Zero-Skip 미구현: 계획서에서 선택 확장이므로 현재 완료 판정의 차단 조건이 아님

---

## 6. 계획서 및 보고서 문서 불일치

구현 문제와 별개로 다음 문서 표기는 현재 상태와 맞지 않는다.

1. `NPU_DEVELOPMENT_PLAN.md` D7 일정에 AXI·BD가 아직 `진행 중`으로 남아 있다.
2. 계획서 마지막 상태가 `A Phase 1+2 완료`까지만 기록되어 Phase 3 완료가 반영되지 않았다.
3. 계획서 성공 조건과 Gate 체크박스가 실제 완료 항목도 모두 미체크 상태다.
4. ~~`PHASE2_SOC_INTEGRATION_REPORT.md` 일부 절에 AXI 시험이 `74 check`로 남아 있다.~~ **[해소] 2026-08-24** — 현재 실제 시험은 `84 check` (`build/xsim_tb_npu_axi.log`). Phase1/Phase2 리포트 · `TODO_LATER` · `interface_contract` · `TEAM_ROLE_PLAN` 정정 완료. §11.2 의 `74 → 84` 비교표, SPEC v1.4 변경 이력, `docs/freeze/` 문서는 **당시 기록이라 그대로 둔다.**
5. 계획서에서 기대한 Pan/Tilt 통합과 Phase 3 보고서가 정의한 보드리스 사전통합의 범위가 다르다.

위 항목은 기능 결함은 아니지만, 진행률 공유나 발표 자료 작성 시 완료 범위를 잘못 전달할 수 있다.

---

## 7. 최종 판정

```text
A 담당 Phase 1~3 보드리스 구현       : PASS
현재 RTL/AXI/PS 소프트웨어 회귀       : PASS
100 MHz Timing                       : PASS
실제 B 모델 적용                     : PENDING
실제 C 제어 모듈 통합                : PENDING
실보드 및 Closed-loop Tracking 검증   : PENDING
전체 개발계획 MVP 완료               : NOT YET
```

**현재 A 담당 구현을 다음 단계로 넘기는 데 방해되는 크리티컬한 내부 결함은 없다.**  
다음 검증 Gate는 B/C 실제 산출물과 실보드가 준비된 뒤의 최종 통합 회귀다.

---

## 8. 관련 문서

- [개발 계획서](NPU_DEVELOPMENT_PLAN.md)
- [Phase 1 NPU Core 보고서](PHASE1_NPU_CORE_REPORT.md)
- [Phase 2 SoC 통합 보고서](PHASE2_SOC_INTEGRATION_REPORT.md)
- [Phase 3 PS 소프트웨어 보고서](PHASE3_PS_SOFTWARE_REPORT.md)
- [문서 인덱스](00_DOCUMENT_INDEX.md)
- [공통 AI 통합 규격](TEAM_COMMON_AI_INTEGRATION_SPEC.md)
- [인터페이스 계약](interface_contract.md)
