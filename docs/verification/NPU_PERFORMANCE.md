# EventCamera의 ARM C와 FPGA NPU 처리 범위

같은 `case00` Event Tensor(64×64×2 INT8)와 같은 weight로 합성곱 4개, INT8 재양자화와 포화, Argmax 및 좌표 복원을 수행합니다. ARM 기준 경로에서는 C가 연산 루프를 실행하고, PL 경로에서는 8개 PE가 INT8 곱셈과 INT32 누산을 실행합니다. ARM의 AXI 설정·상태 조회는 PS에 있습니다. [ARM C 기준 모델](../../sw/cpu_baseline.c) · [NPU RTL](../../rtl/npu/npu_datapath.v)

## 현재 모델의 XSim 계층별 시간

Vivado/XSim 2024.2의 `tb_npu_full`을 최종 `case00`으로 실행했습니다. 표의 구간 시간은 testbench가 각 `conv_done`에서 읽은 누적 `cycle_cnt`의 차이이며, 단계 사이 제어 클럭을 포함합니다. 마지막 행의 70클럭은 Conv4 완료 검사부터 최종 DONE까지입니다. [XSim 로그 발췌](../../results/npu_latency_xsim.txt)

| 완료점 | 누적 클럭 | 직전 완료점부터의 클럭 | 시간 @100 MHz |
|---|---:|---:|---:|
| Conv1 | 35,843 | 35,843 | 358.43 µs |
| Conv2 | 81,415 | 45,572 | 455.72 µs |
| Conv3 | 122,635 | 41,220 | 412.20 µs |
| Conv4 | 125,775 | 3,140 | 31.40 µs |
| Argmax 및 DONE | **125,845** | 70 | 0.70 µs |
| **전체 코어 추론** | **125,845** | **125,845** | **1,258.45 µs** |

통합 시험 `tb_top_system_c`의 세 프레임도 각각 125,845클럭에 X=36, Y=28, score=43을 출력했습니다. 세 번째 프레임은 이벤트 경로의 Direct START를 사용합니다. 8,192바이트의 PL 내부 Tensor 전송은 1 byte/cycle 기준 81.92 µs입니다. 코어 타이머는 입력 적재 후 START를 수락한 시점부터 DONE까지 셉니다. [Event Tensor 규격](../TEAM_COMMON_AI_INTEGRATION_SPEC.md) · [100 MHz 배치배선 보고서](../../results/bd_timing_cfull.rpt)

## CPU 비교 근거

호스트에서 ARM용 C 정수 구현을 검증해 `case00–02`의 중간 텐서와 최종 결과를 포함한 **21개 검사**가 통과했습니다. 별도 보드 시험의 STEP 6은 Global Timer가 0 tick을 반환해 ARM 지연이 확정되지 않았습니다. ARM 보드 측정 코드에는 입력을 미리 적재한 INT8 모델의 반복 평균과 PL `CYCLE_CNT`를 읽는 경로가 있습니다. [ARM 시험 이력](../PHASE4_VERIFICATION_LOG.md#16-step-6-sdt-global-timer--보드-1차-시험-fail-과-수정-2026-08-28) · [측정 코드](../../sw/npu_test.c)

```bash
make -C sw cpu
./sim/run_sim.sh tb_npu_full tb_top_system_c
```
