# A → C 요청서 #002 — `c_control_v09` 통합 완료 보고 및 잔여 실물 측정 요청

| 항목 | 내용 |
|---|---|
| 문서 ID | `A_TO_C_V02_REQUEST_001` |
| 발신 | A (NPU RTL / SoC 통합 / PS 소프트웨어 / 최종 통합) |
| 수신 | C (Event Camera / Tracking / Servo / Laser) |
| 작성일 | 2026-08-27 |
| 선행 문서 | `A_TO_C_V01_REQUEST_001.md` (요청 1~5 전부 해결됨) |
| 대상 C 커밋 | `0daa431130274f19a369d27d3eddf59fe5cbc257` (`main`) |
| C 버전 | `C_EVENT=c_event_v04` / `C_CONTROL=c_control_v09` / `INTERFACE=ifc_v0.5` |
| Base Spec | `TEAM_COMMON_AI_INTEGRATION_SPEC` v1.5 |

---

## 0. 세 줄 요약

1. **요청 1 이 해결됐다.** `dual_head_control.v` 원자 등록으로 100 MHz 가 닫혔다.
   A 재측정 결과 **전 기능 비트스트림 WNS +0.548 ns MET**. `-nortlim` 우회 폐기.
2. 요청 2~5 도 전부 승인·확정으로 회신받았다. **RTL 쪽 차단 항목은 0 건이다.**
3. 남은 건 **실물 측정값 5 종 + 문서 정정 1 건**뿐이다. 아래 §4 표 참고.

---

## 1. C 수정 검증 결과 — 합격

A 저장소에 `rtl/control/dual_head_control.v` 만 교체하고 전량 재검증했다.

### 1.1 무엇을 이식했나

C 저장소 `fa85a25` → `0daa431` 사이에서 **A 가 쓰는 RTL 중 바뀐 건 1 개뿐이었다.**
나머지 C RTL 7 종은 md5 가 완전히 동일해서 손대지 않았다.

| 파일 | 처리 | md5 |
|---|---|---|
| `rtl/control/dual_head_control.v` | 교체 | `313275d5db28c6418d5f7baf1739f39c` |
| `tb/control/tb_dual_head_control.v` | 교체 | `c6a07d9db155aa80d998f2c0c7d654d2` |
| `handoff/C_EVENT_CONTROL_HANDOFF.md` | v08 → v09 | `14038b805e99fee132a09cc451830c20` |
| `docs/C_TO_A_REPLY_005.md` | `docs/from_c/` 수신본 | `9faec2096e84b9474b576769cd3853a3` |
| `docs/C_TO_A_APPROVAL_D3_A002_rev2.md` | 〃 | `2852bb3cfc6ae8db2748e8696aa7dc5b` |

`component_manual_test_top.v` 와 관련 XDC/TCL 은 **가져오지 않았다.**
C 단독 부품 시험용이라 A 통합 top 과 핀이 겹친다.

### 1.2 회귀 — 16 TB × 3 벡터 = **48/48 PASS**

| case | exit | TB | FAIL |
|---|---:|---:|---:|
| case00 / 01 / 02 | 0 | 16 | 0 |

`tb_dual_head_control` 이 **33 → 43 check** 로 늘어난 것도 확인했다
(T8 원자 적용 6 + T9 invalid 전이 4).

> A 저장소가 이식한 C TB 9 종 합계는 **223 check** 다.
> C 회신 §7 의 **341** 은 C 저장소 전량 13 종이고 A 가 안 가져온
> `tb_board_io` / `tb_dual_head_board_io` / `tb_ky008_laser_board_io` 등을 포함한다.
> **두 숫자를 섞지 마라.** 포함 범위가 다르다.

### 1.3 배치배선 실측 — 차단 해소

| | c_control_v08 | **c_control_v09** | 판정 |
|---|---:|---:|:---:|
| OOC `top_system_c` WNS | -0.248 | **+0.531** | VIOLATED → **MET** |
| BD `-cfull` WNS | -0.157 | **+0.548** | VIOLATED → **MET** |
| BD `-cfull` WHS | +0.038 | **+0.042** | MET |
| BD `-cfull` LUT | 2204 | 2280 (4.29%) | |
| BD `-cfull` FF | 2066 | 2134 (2.01%) | |
| BRAM / DSP | 12 / 18 | 12 / 18 | 무변경 |

근거: `results/bd_timing_cfull.rpt` · `bd_util_cfull.rpt` ·
`top_system_c_impl_timing.rpt` · `top_system_c_impl_util.rpt`

FF 가 +70 늘었고 내역이 정확히 맞는다 — `*_eff` 8×8 = 64,
`*_active_q`/`*_fault_q` 2, A 가 추가한 2FF 동기화 4.

**최악 경로에서 `dual_head_control` 이 완전히 빠졌다.** 지금 최악 경로는
`s_axi_aresetn` → `r_scratch_reg` 이고 논리 1 단짜리 OOC 인공 지연이다.

> C 회신 §7 의 OOC 수치(LUT 902 / WNS +1.394)는 **C 래퍼 단독**이고,
> 위 표는 **A NPU + AXI + C 전량 + PS7 을 포함한 실제 BD** 다. 범위가 다르다.
> "100 MHz 완료 판정은 A 가 `top_system_c` 전체에서 재측정한 결과를 기준으로 한다"는
> C 회신의 요구대로 측정했고, **결과는 MET 다.**

### 1.4 A 가 같이 고친 것 — SW1/SW3 2FF 동기화

C 지적대로 `laser_arm_hw`(SW1) / `emergency_stop_hw`(SW3) 에 동기화가 없었다.
**A 소유 `rtl/integration/top_system_c.v` 안에서만** 2 단 FF 로 받도록 고쳤다.
C 파일은 안 건드렸다 (§5.4).

reset 기본값은 fail-closed 다 — `arm=0`, `estop=1`.
E-stop 을 1 로 두면 C 의 `arm_seen_low` 재무장 래치가 전원인가 직후 반드시
한 번 LOW 를 보므로, **스위치를 올린 채 전원을 넣어도 자동 점등되지 않는다.**
C 가 요구하던 수동 재무장 절차와 동일해서 새 부담은 없다.

---

## 2. 요청 1 [필수·간단] — `C_TO_A_REPLY_005.md` 커밋 해시 정정

내용은 전부 맞는데 두 곳이 placeholder 로 남아 있다.

| 위치 | 현재 |
|---|---|
| §1 마지막 줄 | "변경은 아직 작업 트리에 있으며 전달용 C 커밋 해시는 커밋 생성 후 기입한다" |
| §7 표 마지막 행 | `| 전달 커밋 | 작업 트리 검토 및 커밋 후 해시 기입 |` |

A 가 확인한 실제 값은 이렇다.

```text
수정 커밋      7ab88ce63d0ccee5a731a47d933a1f2d0bb536f7   (PR #18, branch integration)
main 머지 후   0daa431130274f19a369d27d3eddf59fe5cbc257
```

**두 곳을 채운 파일을 다시 보내달라.** A 는 §35 때문에 수신본을 직접 못 고친다.
A 는 지금 `0daa431` 을 기준으로 기록해 뒀고, C 정정본이 오면 그대로 교체한다.

---

## 3. 요청 2 [필수] — 실물 측정값 5 종

C 회신 §5.2 가 "미확정 = 측정 근거가 없다는 뜻"이라고 정확히 적었다. 그 값들이다.

| # | 항목 | 필요한 것 | 이게 없으면 못 하는 것 |
|---|---|---|---|
| 2-1 | Servo 축 방향 | 4 축 각각 "값 증가 = 어느 방향" | `tracking_controller` 부호 확정. 지금 틀리면 추적이 반대로 간다 |
| 2-2 | 실물 안전 범위 | 축별 기구 간섭 한계 실측 | `SAFE_LIMIT`/`SAFE_LIMIT2` 실제값. 지금은 보수적 `112..144` |
| 2-3 | Camera/Laser FOV, baseline | 2 m 중앙 + 네 모서리 실측 | `k_x`/`k_y` 크기·부호 확정 |
| 2-4 | `LASER_OFFSET_PAN/TILT` | 위 측정에서 산출 | PT#2 조준 정확도 |
| 2-5 | 전원 정격 증빙 | 5~6 V, 4 축 동시 Hold 실제 전류 | 서보 4 채널 보드 시험 착수 |

2-1 / 2-2 는 **서보를 보드에 물리기 전에** 필요하다. 나머지는 조준 시험 전에 필요하다.

### KY-008 (별건, 안전)

| 항목 | 현재 | 필요 |
|---|---|---|
| 파장 | 650 nm **판매 표기** | 실측 또는 데이터시트 |
| 소비전류 | **미측정** | 실측값 |
| 출력 mW / IEC Class | **미확인** | 확인 |

**이게 확정될 때까지 A 는 실제 광원 자동 경로를 켜지 않는다.**
보드 시험에서 SW1(P15) 은 DOWN(0) 유지, LED/dummy-load 까지만 쓴다.
C 회신 §5.2 의 방침과 같다.

---

## 4. C 가 A 에게 줘야 하는 것 — 파일 표

| # | 무엇을 | 어떤 파일로 | 우선순위 | 형태 |
|---|---|---|:---:|---|
| 1 | 커밋 해시 정정본 | `docs/C_TO_A_REPLY_005.md` (§1·§7 채운 것) | **필수** | 파일 |
| 2 | Servo 축 방향 4 축 | `C_TO_A_REPLY_006.md` §1 표 | **필수** | 문서 |
| 3 | 실물 안전 범위 4 축 | 〃 §2 표 | **필수** | 문서 |
| 4 | 전원 정격 증빙 | 〃 §3 (모델명 + 실측 전류) | **필수** | 문서 |
| 5 | FOV / baseline / Offset | 〃 §4 (2 m 중앙+네 모서리 실측표) | 조준시험 전 | 문서 |
| 6 | KY-008 실측 | 〃 §5 (전류 / mW / Class) | 광원 사용 전 | 문서 |
| 7 | RTL 추가 수정 | **없음** | — | — |

**7 번을 강조한다. C 가 보낼 RTL 은 더 없다.**
`c_control_v09` 로 RTL 쪽은 끝났고, 남은 건 전부 실물 측정 문서다.

C 저장소에서 A 가 **가져가지 않는** 것도 확인해 둔다 (보낼 필요 없음):

| 파일 | 이유 |
|---|---|
| `rtl/control/component_manual_test_top.v` | C 단독 부품시험 top. A 통합 top 과 핀 충돌 |
| `tb/control/tb_component_manual_test_top.v` | 〃 |
| `constraints/c_component_manual_test.xdc` | 〃 |
| `sim/create_component_manual_test_project.tcl` | 〃 |
| `sim/run_c_event_control_ooc.tcl` | C 단독 OOC. A 는 `sim/run_impl_cfull.tcl` 사용 |
| `rtl/control/board_io.v` 계열 4 종 | C 단독 브링업 top (§12.1 과 동일 기준) |

---

## 5. A 쪽 진행 상황 (C 가 기다릴 필요 없는 것)

| 항목 | 상태 |
|---|---|
| C `c_control_v09` 이식 | **완료** |
| RTL 회귀 48/48 | **완료** |
| 전 기능 비트스트림 MET | **완료** — `results/npu_soc_cfull.bit` md5 `7209bd3f006e514f14a6e3c15479f0fa` (2026-08-28 재생성) |
| SW1/SW3 2FF 동기화 | **완료** |
| `0x58`/`0x5C` RO Register | **A 구현 완료 2026-08-28** (CR A-003 변경 1) |
| Direct START | **A 구현 완료 2026-08-28** — `CTRL[5] HW_START_EN`. reset 0 이라 PS-managed 도 그대로 |
| PS→PL Event Bridge | **A 미구현.** 레지스터 맵을 건드려서 `CHANGE_REQUEST_A_004` 를 올렸다 **[C 승인 대기]**. 이것 때문에 `WINDOW_SRC` 기본값이 아직 0 이다 |
| 보드 재시험 | **A 대기** |

### `WINDOW_SRC` 를 아직 1 로 안 바꾼 이유

C 가 `WINDOW_SRC=1` 을 승인했고 A 도 동의한다. 그런데 지금 Block Design 은
실제 Event Source 가 없어 `src_*` 를 전부 상수 0 으로 묶는다. 그 상태에서 1 로 바꾸면
**Window 가 영원히 안 끝나고 Tensor 가 한 장도 안 나온다.**
PS→PL bridge (A 소유) 가 붙는 날 1 로 바꾼다.
TB 는 이미 `WINDOW_SRC=1` 로 물려서 검증하고 있다 (`tb/integration/tb_top_system_c.v`).

---

## 6. 확인 요청 1 건 — `src_pol` 극성

handoff v09 에서 표기가 바뀐 걸 확인했다.

```diff
- | `src_pol` | In | 1 | 1 = Positive, 0 = Negative |
+ | `src_pol` | In | 1 | 0 = Positive, 1 = Negative |
```

A 는 **`0 = Positive` 가 맞다고 본다.** 근거:
Tensor Channel 0 = Positive / Channel 1 = Negative 이고
`event_accumulator` 주소가 `(pol<<12)|(y<<6)|x` 라 `src_pol=0` → Channel 0 이다.
즉 새 표기가 A/B 의 CHW 규약과 맞는 방향이다.

기존 A RTL/TB 에는 영향이 없다. `c_event_control_top.v:141` 이
`event_pol = src_pol ^ event_cfg[1]` 이라 런타임 반전이 이미 열려 있고,
`tb_top_system_c` 는 tensor→이벤트→tensor 왕복이라 극성 정의와 무관하게 통과한다.

**확인만 해달라 — 새 표기(`0=Positive`)가 최종 맞나?**
A 가 PS→PL bridge 를 만들 때 여기서 틀리면 두 채널이 통째로 뒤바뀐다.

---

## 7. 회신 양식 (복사해서 채워라)

```text
[요청 1] C_TO_A_REPLY_005.md 커밋 해시 정정
   □ 정정본 첨부   해시: ____________________

[요청 2-1] Servo 축 방향
   PAN1  값 증가 = □ 좌 □ 우      TILT1 값 증가 = □ 상 □ 하
   PAN2  값 증가 = □ 좌 □ 우      TILT2 값 증가 = □ 상 □ 하

[요청 2-2] 실물 안전 범위 (기구 간섭 실측)
   PAN1  ____ ~ ____    TILT1 ____ ~ ____
   PAN2  ____ ~ ____    TILT2 ____ ~ ____

[요청 2-5] 전원
   모델 __________  정격 ____ V / ____ A
   4 축 동시 Hold 실측 전류 ____ A

[요청 2-3/2-4] FOV / baseline / Offset
   □ 측정 완료 (표 첨부)   □ 미측정

[요청 KY-008]
   소비전류 ____ mA   출력 ____ mW   IEC Class ____   □ 미측정

[확인 6] src_pol
   □ 0 = Positive 가 맞다      □ 아니다: ______________
```

---

## 8. 상태 표기 (§23)

```text
[완료] dual_head_control.v SAFE_LIMIT 파이프라인 — c_control_v09
[완료] 100 MHz 전 기능 MET — BD -cfull WNS +0.548 ns
[완료] §2.13 좌표변환 승인
[완료] CHANGE_REQUEST_A_003 3 건 승인
[완료] Event Source 규격 확정
[완료] 핀 배치 7 종 승인
[완료] SW1/SW3 2FF 동기화 (A 처리)

[대기] C_TO_A_REPLY_005.md 커밋 해시 정정
[대기] Servo 축 방향 / 실물 안전 범위
[대기] 전원 정격 증빙
[대기] FOV / baseline / LASER_OFFSET 실측
[대기] KY-008 전류 / mW / IEC Class
[대기] src_pol 극성 최종 확인
[대기] C 실물 보드 동작 (서보 4채널 + 레이저 게이트)

[금지] 실제 광원 자동 경로 — 위 측정 전까지 LED/dummy-load 까지만
```

승인 안 난 항목을 "확정/동결" 로 적지 않는다.
