# Project06_EventCamera 문서 인덱스

이 인덱스는 최종 통합 규격, 검증·운용 자료, A/B/C 인계 및 최신 소통 문서만 안내한다.

## 1. 공통 규격과 계약

| 문서 | 용도 |
|---|---|
| TEAM_COMMON_AI_INTEGRATION_SPEC.md | 전체 시스템의 신호, 텐서, 양자화, 제어 및 안전 규격 |
| NPU_DEVELOPMENT_PLAN.md | NPU·SoC·Event/Control 통합 개발 계획 |
| TEAM_ROLE_PLAN.md | A/B/C 소유권과 통합 경계 |
| interface_contract.md | RTL 포트, 좌표계, AXI Register Map 계약 |
| integration_manifest.md | 통합 버전, 파일, 해시 및 산출물 대조표 |
| change_log.md | 최종 규격으로 수렴된 변경 이력 |

## 2. 검증과 운용

| 문서 | 용도 |
|---|---|
| PHASE1_TO_PHASE3_VERIFICATION_REPORT.md | NPU Core, AXI/SoC, PS 소프트웨어 통합 검증 |
| PHASE4_VERIFICATION_LOG.md | A+C 통합 회귀, 배치배선, Bitstream 및 보드 검증 근거 |
| PHASE4_BOARD_TEST_GUIDE.md | Zybo Z7-20 보드 프로그램·자체시험 절차 |
| LIVE_RUNTIME_GUIDE.md | PS Color Gate–FPGA NPU Live 시연 절차 |
| MONITORING_APP_IMPLEMENTATION_GUIDE.md | 모니터링 애플리케이션 구조와 실행 방법 |
| runbooks/ONE_DAY_BLUE_TARGET_DEMO_RUNBOOK.md | 통제된 파란 표적 시연 운영 순서 |

## 3. Freeze 규격과 승인

| 문서 | 방향·내용 |
|---|---|
| freeze/D3_B_to_A_CNN_Convolution_Freeze_Request.md | B → A, CNN Convolution 경계 규격 |
| freeze/D3_FREEZE_APPROVAL_A_TO_B_001.md | A → B, CNN Convolution 규격 승인 |
| freeze/D3_FREEZE_REQUEST_A_001.md | A → B/C, CHW·Argmax·target_valid·Input Buffer 계약 |
| freeze/D3_FREEZE_REQUEST_A_002.md | A → B/C, AXI Register Map·Pan/Tilt 좌표변환 계약 |
| ../B_TO_A_FREEZE_APPROVAL_001.md | B → A, D3 Freeze 승인 원본 |
| from_c/C_TO_A_APPROVAL_D3_A002_rev2.md | C → A, PT#2 좌표변환식 승인 |

## 4. A/B/C 최종 인계·납품

| 문서 | 방향·내용 |
|---|---|
| ../handoff/A_NPU_HANDOFF.md | A → 전체, NPU/AXI/SoC 통합 인계 |
| ../handoff/B_TO_A_DELIVERY_SPEC.md | A → B, Weight·Requant·Golden 전달 규격 |
| ../handoff/B_MODEL_HANDOFF.md | B → A, 최종 INT8 모델 인계 |
| ../handoff/B_TO_A_V06_E4_FINAL_DELIVERY_001.md | B → A, V06 E4 최종 납품 |
| ../handoff/C_EVENT_CONTROL_HANDOFF.md | C → A, Event/Tracking/Servo/Safety RTL 인계 |
| ../handoff/C_TO_A_DELIVERY_SPEC.md | A → C, Event/Control RTL 전달 규격 |

## 5. 최신 소통 문서

| 문서 | 방향·상태 |
|---|---|
| ../A_TO_B_V06_E4_DEMO_FINAL_APPROVAL_001.md | A → B, V06 E4 최종 승인 |
| ../A_TO_C_V02_REQUEST_001.md | A → C, C RTL 통합 검수 및 실물 계측 요청 |
| from_c/C_TO_A_REPLY_005.md | C → A, Runtime SAFE_LIMIT·Event Source·안전 규격 최신 회신 |
| CHANGE_REQUEST_A_004_ps_pl_event_bridge.md | A → C, PS→PL Event Bridge 현재 변경 요청 |

## 6. 구현 폴더

| 경로 | 내용 |
|---|---|
| rtl/ | A NPU/AXI 및 C Event/Control Verilog RTL |
| tb/ | NPU·AXI·Event·Control·통합 self-checking testbench |
| sw/ | PS 드라이버, 보드 자체시험, Live Tracker |
| ai/ | Dataset, Training, Quantization, Integer Golden |
| weights/ | 최종 INT8 Weight와 Requantization 파라미터 |
| test_vectors/ | case00/01/02 Golden 및 회귀 벡터 |
| sim/ | XSim·합성·배치배선·Block Design 재현 스크립트 |
| constraints/ | Zybo Z7-20 XDC |
| results/ | Bitstream, XSA, ELF, Timing·Utilization 리포트 |
