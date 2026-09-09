# CHANGE REQUEST A-004 — PS→PL Event Bridge 용 Register 신설

| 항목 | 내용 |
|---|---|
| 문서 ID | `CHANGE_REQUEST_A_004` |
| 발신 | A (NPU RTL / SoC / 통합 / PS 소프트웨어) |
| 수신 | C (Event Camera / Servo / Laser), B (참고) |
| 작성일 | 2026-08-28 |
| 근거 | 공통 지침 §20 / §22, `docs/from_c/C_TO_A_REPLY_005.md` §3 (Event Source 확정) |
| 상태 | **[대기]** — C 회신 전. A 는 구현하지 않았다 |

---

## 0. 왜 이 문서가 먼저인가

공통 지침 **§22** 는 공유 인터페이스(레지스터 맵·포트·좌표계) 변경은
CHANGE REQUEST 를 먼저 올리고 코드는 그 다음이라고 못박고 있다.
아래는 **레지스터 맵에 새 Offset 을 추가**하는 요청이다. 그래서 문서가 먼저다.

CR A-003 이 승인·구현되면서 A 쪽에 남은 미구현 항목은 이 Bridge 하나다.
`docs/CHANGE_REQUEST_A_003_c_integration.md` §5 표의 마지막 줄
(`WINDOW_SRC` **[보류]**) 이 풀리지 않는 이유도 전부 이것 때문이다.

---

## 1. 무엇이 막혀 있나

C 가 `C_TO_A_REPLY_005.md` §3 에서 Event Source 를 확정했다.

```text
Sensor    : 640 x 480 YUYV, 30 FPS
생성 방식 : 연속 프레임 차분 (Frame Difference)
Threshold : 8
좌표계    : X 왼쪽→오른쪽, Y 위→아래, Crop/Padding/반전 없음 (§14.1)
극성      : src_pol  0 = Positive, 1 = Negative
```

**즉 이벤트를 만드는 주체는 PS 다.** USB Webcam 프레임을 PS 가 읽고
차분해서 이벤트 목록을 만든다. 그런데 그 이벤트를 PL 로 넣을 통로가 없다.

현재 `rtl/integration/top_system_c.v` 의 `src_*` 입력은 Block Design 에서
**전부 상수 0 으로 묶여 있다** (`sim/run_bd.tcl`). 실물 이벤트 소스가
없기 때문이다. 그 결과:

| | 지금 | 이 CR 이 승인되면 |
|---|---|---|
| `src_valid` | 상수 0 | PS 가 write 할 때마다 1 cycle |
| `src_window_end` | 상수 0 | PS 가 프레임 경계마다 1 cycle |
| `WINDOW_SRC` | **0** (내부 33.333 ms 타이머) | **1** (PS 가 준 실제 프레임 경계) |
| event_adapter Binning 곱셈기 | 최적화로 사라짐 | 실제로 동작 |
| BD 리소스 수치 | OOC 수치보다 작음 | OOC 와 같은 범위 |

`WINDOW_SRC` 를 지금 1 로 바꾸면 Window 가 영원히 안 끝나서 Tensor 가
한 장도 안 나온다. 그래서 C 가 §4 에서 `WINDOW_SRC=1` 을 승인했는데도
A 기본값은 아직 0 이다. **이 Bridge 가 그 자물쇠다.**

---

## 2. 요청 내용 — `0x60 EVENT_IN` (WO) 1 개

### 2.1 Offset

| Offset | 이름 | 방향 | 폭 | 소유 |
|---|---|---|---|---|
| `0x60` | `EVENT_IN` | **WO** | 32 | A (배선) / C (필드 의미) |

`0x00`~`0x5C` 는 **한 비트도 안 바뀐다.** §20 "뒤에 추가" 규칙을 지킨다.
`npu_axi.v` 의 주소 디코드는 이미 `awaddr[6:2]` (word 0~31 = byte `0x00`~`0x7C`)
라 **주소 폭 변경이 필요 없다.** write case 하나만 늘어난다.

### 2.2 Bit 배치 (제안)

```text
 31        25 24     23        22 21          11 10           0
+------------+-------+-----------+--------------+-------------+
|  reserved  | VALID | WINDOW_END|      Y       |      X      |
|     0      |       |           |   (0..479)   |  (0..639)   |
+------------+-------+-----------+--------------+-------------+
                             ^ bit22 = POL 가 아니다. 아래 주의
```

| bit | 이름 | 의미 |
|---|---|---|
| `[10:0]` | `X` | 센서 원본 X. 0..`SENSOR_W-1`. Binning 은 C 의 `event_adapter` 가 한다 |
| `[21:11]` | `Y` | 센서 원본 Y. 0..`SENSOR_H-1` |
| `[22]` | `POL` | **0 = Positive, 1 = Negative** (handoff v09 §1 표기) |
| `[23]` | `WINDOW_END` | 1 이면 이 write 뒤에 `src_window_end` 를 1 cycle 낸다 |
| `[24]` | `VALID` | 1 이면 이벤트 1 건을 주입한다 (`src_valid` 1 cycle) |
| `[31:25]` | — | 0. 무시한다 |

> 위 그림의 bit22 칸에 `POL` 이 들어간다. 표가 정본이다.

### 2.3 동작

```verilog
// npu_axi.v W_WRITE 상태에서 (구현 예정. 지금은 없다)
A_EVENT_IN: begin
    ev_x       <= wdata_q[10:0];
    ev_y       <= wdata_q[21:11];
    ev_pol     <= wdata_q[22];
    ev_valid   <= wdata_q[24];      // 1 cycle
    ev_win_end <= wdata_q[23];      // 1 cycle (VALID 와 같이 쓰면 다음 cycle)
end
```

- `VALID=1, WINDOW_END=0` → 이벤트 1 건
- `VALID=0, WINDOW_END=1` → 프레임 경계 1 회
- **둘 다 1** → 이벤트를 먼저 1 cycle 내고, **다음 cycle** 에 `window_end`.
  `event_adapter` 가 2 단 파이프라인이라 순서가 보존된다 (`event_adapter.v` 머리주석).
- 둘 다 0 → 아무 일도 안 일어난다 (write 는 정상 응답)

### 2.4 왜 FIFO 가 없어도 되나

`event_adapter` 는 **1 cycle 에 1 이벤트**를 받는다. backpressure 신호가 없다.
AXI4-Lite write 한 건은 `npu_axi.v` FSM 상 최소 `W_IDLE→W_WRITE→W_WAIT→W_RESP`
**4 cycle** 이고, PS 쪽 store 지연까지 넣으면 실제로는 더 길다.
즉 **PS 가 adapter 를 앞지르는 것이 구조적으로 불가능하다.** FIFO 불필요.

전송 구간(Window 종료 후 8192 cycle Tensor 전송)에 이벤트가 들어오면
`event_accumulator` 의 ping-pong 이 반대쪽 버퍼로 받는다. 넘치면
`INPUT_STAT[2] OVERRUN` 이 선다 — 이미 있는 진단 경로를 그대로 쓴다.

### 2.5 처리량 추정 — **미측정. 계산값이다**

| | 값 | 근거 |
|---|---|---|
| AXI write 1 건 | ≥ 4 cycle = 40 ns | `npu_axi.v` write FSM. **RTL 구조상 하한** |
| PS store 실측 | **미측정** | 보드에서 재야 한다 |
| 33.333 ms Window | — | `WINDOW_US` 기본값 |

> **§35 준수 — 여기에 "초당 몇 이벤트" 를 쓰지 않는다.**
> AXI write FSM 의 cycle 수는 RTL 을 읽어서 아는 값이지만, PS 쪽 store
> 지연은 보드에서 재기 전에는 모른다. Bridge 구현 뒤 `npu_test.c` 에
> 측정 STEP 을 붙이고 그때 숫자를 넣는다.

### 2.6 대안을 왜 안 쓰나

| 대안 | 왜 안 쓰나 |
|---|---|
| PS 가 `INBUF_DATA(0x40)` 로 Tensor 를 직접 넣는다 | 이미 있다 (`INPUT_SRC=0`). 하지만 C 의 `event_adapter`/`event_accumulator` 를 통째로 우회한다. Binning·Window·OVERRUN 진단이 전부 빠져서 "C 를 포함한 통합" 이 아니게 된다 |
| AXI4 Full + DMA | 이벤트 수가 프레임당 수천 단위라 4 KB 미만이다. SmartConnect·DMA IP 를 추가하는 비용이 이득보다 크다 |
| PL 안에 프레임 차분 로직을 넣는다 | 640×480 프레임 2 장 = 600 KB. BRAM 140 개짜리 xc7z020 에 안 들어간다 |

---

## 3. 같이 바뀌는 것

| 파일 | 변경 | 소유 |
|---|---|---|
| `rtl/integration/npu_axi.v` | `A_EVENT_IN` write case + 출력 포트 5 개 | A |
| `rtl/integration/top_system.v` | `ev_*` 출력 포트 통과 | A |
| `rtl/integration/top_system_c.v` | `ev_*` → `u_c.src_*` mux, `WINDOW_SRC` **0 → 1** | A |
| `sim/run_bd.tcl` | `src_*` 상수 0 배선 **제거** | A |
| `sw/npu_regs.h` · `npu_driver.c` | `NPU_EVENT_IN` + `npu_push_event()` | A |
| `sw/sim/npu_mock.c` | 같은 계약 복제 (지뢰 목록) | A |
| `tb/integration/tb_top_system_c.v` | AXI 로 이벤트를 넣어 golden 재현 | A |
| **`rtl/event/` · `rtl/control/`** | **변경 없음** | C (§5.4) |

**C 가 고칠 RTL 은 없다.** `src_*` 포트 규격을 그대로 쓴다.

`WINDOW_SRC` 를 1 로 바꾸는 것은 C 가 `C_TO_A_REPLY_005.md` §4 에서
이미 승인한 값이다. 이 CR 은 그 승인을 **실행 가능하게** 만드는 것뿐이다.

### 3.1 ⚠ 구현할 때 같이 옮겨야 하는 것 — 미정의 Offset 시험 주소

**지금 `0x60` 은 "미정의 Offset" 시험용 주소로 쓰이고 있다.**
CR A-003 에서 `0x58` 이 진짜 Register 가 되면서 옮겨 온 자리다.
이 CR 로 `0x60 EVENT_IN` 을 구현하는 순간 **같은 사고가 반복된다** —
읽으면 0 이 나올 줄 알았던 주소가 실제 Register 가 되는 것이다.

```text
tb/integration/tb_npu_axi.v   localparam UNKNOWN = 12'h60   ->  12'h64
sw/npu_test.c   STEP 2        npu_io_write32(0x60u, ...)     ->  0x64u
                              chk(npu_io_read32(0x60u) == 0) ->  0x64u
```

`0x64` 는 `awaddr[6:2]` 디코드 범위(`0x00`~`0x7C`) 안이고 아무 case 에도
안 걸리므로 `default` 로 떨어진다 — 미정의 Offset 시험 조건을 그대로 만족한다.

**이 항목을 구현 체크리스트 첫 줄에 둔다.** 안 옮기면 `0x60` 이 write only 가
되어 read 0 검사가 통과해 버리고(WO 라 read 는 0), 시험이 조용히 무의미해진다.

---

## 4. C 에게 확인받아야 할 것

이 세 가지만 확인해 주면 A 가 바로 구현한다.

| # | 확인 항목 | A 제안 |
|---|---|---|
| 1 | `EVENT_IN` bit 배치 (§2.2) | 그대로 승인 / 수정 요청 |
| 2 | `POL` 극성 | **0 = Positive**. handoff v09 §1 과 같은 방향이 맞나 |
| 3 | 좌표가 **Binning 전 원본** 인가 | X 0..639 / Y 0..479 를 그대로 넣고 Binning 은 `event_adapter` 가 한다. 맞나 |

`POL` 은 `A_TO_C_V02_REQUEST_001.md` §6 의 `src_pol` 확인 요청과 같은
사안이다. **거기서 답이 오면 이 항목은 자동으로 닫힌다.**

---

## 5. 회신 양식

```text
[변경 1] 0x60 EVENT_IN 신설
   □ 승인   □ bit 배치 수정 요청 : ______   □ 다른 방식 제안 : ______

[확인 2] src_pol 극성
   □ 0 = Positive 가 맞다   □ 반대다 (1 = Positive)

[확인 3] EVENT_IN 의 X/Y 는 Binning 전 센서 원본 좌표
   □ 맞다   □ 아니다 : ______
```

---

## 5.1 A 구현 체크리스트 (승인 후)

```text
[ ] 0. tb_npu_axi UNKNOWN 12'h60 -> 12'h64,  npu_test.c STEP 2 0x60 -> 0x64   <- 먼저
[ ] 1. npu_axi.v   A_EVENT_IN(5'h18) write case + ev_* 출력 포트 5
[ ] 2. top_system.v / top_system_c.v  ev_* -> u_c.src_* 배선
[ ] 3. top_system_c.v  WINDOW_SRC 기본값 0 -> 1
[ ] 4. run_bd.tcl  src_* 상수 0 배선 제거
[ ] 5. npu_regs.h / npu_driver.c / npu_mock.c  같은 계약
[ ] 6. tb_top_system_c  AXI 로 이벤트 주입해 golden 재현하는 FRAME 추가
[ ] 7. VERSION 0x4E50_0101 -> 0x4E50_0102  (CR A-003 §6.3 과 같은 이유)
[ ] 8. 회귀 48/48 + 배치배선 + 비트스트림 + ELF 재생성 + md5 갱신
```

---

## 6. 상태 표기 (§23)

| 변경 | 승인 | A 구현 |
|---|---|---|
| 1. `0x60 EVENT_IN` 신설 | **[대기]** | **[미착수]** |
| 2. `WINDOW_SRC` 0 → 1 | (값 자체는 REPLY_005 §4 에서 **승인**) | **[보류]** — 변경 1 없이는 못 켠다 |

**승인 전까지 A 문서 어디에도 "확정"/"동결" 로 적지 않는다.**
현재 동작 경로는 이 CR 없이도 정상이다 — PS 가 `INPUT_SRC=0` 으로
Tensor 를 직접 넣는 bring-up 경로이고, `tb_top_system` 27 check 로 검증돼 있다.
Closed-loop 실시간 동작만 이 CR 을 기다린다.
