# 하루 내 파란 표적 추적·레이저 시연 준비 Runbook

| 항목 | 내용 |
|---|---|
| 문서 목적 | B 결과 대기 중 A가 할 일과 B 실패 시 직접 진행할 축소 시연 절차 |
| 작성일 | 2026-08-29 |
| 최종 기한 전제 | 다음 날 구현 완료 및 최종 시연 영상 촬영 |
| 표적 | 시연 환경에서 유일한 무광 파란 Marker 1개 |
| 보존 대상 | A NPU RTL, C Control/Safety RTL, Register Map, Tensor/CNN 형상 |
| 정식 B 요청 | `A_TO_B_V06_AC_PRESERVING_MODEL_REDESIGN_001.md` |
| 후속 진단 | `A_TO_B_V06_LOCALIZATION_DIAGNOSTIC_001.md` |

이 문서는 장기 정본 설계를 대체하지 않는 **하루 시연용 실행 가이드**다. 수치와 완료 상태는
실측 뒤 정식 검증로그에 반영한다.

---

## 0. 결론부터

B를 기다리기만 하면 안 된다. 내일 시연에서 가장 큰 위험은 Weight가 아니라 다음 세 가지다.

1. 현재 `npu_test.elf`는 STEP 1~7을 한 번 실행하고 무한 대기하는 자체시험 프로그램이다.
2. 현재 PS는 standalone bare-metal이고 USB Webcam/UVC 캡처 코드가 없다.
3. PC 또는 Camera Frame에서 만든 실시간 Tensor를 Zybo로 계속 보내는 Runtime 경로가 없다.

따라서 B가 완벽한 Weight를 보내도 현재 상태 그대로는 Webcam 실시간 추적 영상이 나오지 않는다.

내일 성공 가능성이 가장 높은 경로는 다음이다.

```text
PC Webcam
  -> Python/OpenCV Color Gate + Frame Difference Tensor
  -> PC-to-Zybo 전송
  -> PS bare-metal 연속 App
  -> INPUT_SRC=0으로 8192-byte Tensor 적재
  -> PL INT8 NPU 위치 추론
  -> 기존 C Tracking / Servo / Laser Interlock
```

이 경로는 A NPU RTL과 C Control/Safety RTL을 바꾸지 않는다. 다만 C의
`event_adapter/event_accumulator` 입력 경로는 우회하므로 발표에서 `C Event 입력 전체 경로까지
실시간 통합`했다고 말하면 안 된다.

---

## 1. 내일 시연 범위 고정

### 1.1 구현할 범위

```text
카메라 시야 안에 파란 Marker가 들어온다.
→ Color Gate가 표적 존재를 확인한다.
→ Event Tensor를 Zybo NPU가 추론한다.
→ NPU x/y에 따라 Camera Head가 중앙 추적한다.
→ C 안전 조건과 좌표변환을 통과한 뒤 Laser Head가 조준한다.
```

### 1.2 이번 시연에서 제외할 범위

- 표적이 시야 밖일 때 자동 탐색/Scan
- 여러 동일 파란 물체 중 특정 개체 구분
- 복잡한 배경과 빠른 Camera Pan 중 범용 성능 주장
- 30 FPS 보장 주장
- C PS→PL Event Bridge 정식 통합 완료 주장

현재 C `tracking_controller`는 `target_valid=0`이면 현재 위치를 Hold한다. 자동 Scan은 구현돼
있지 않으므로 표적을 먼저 Camera FOV 안에 넣어야 한다.

### 1.3 발표 문구

허용:

```text
PC/PS Color Gate가 유일한 파란 표적의 존재를 확인하고,
Zybo PL의 INT8 TinyCNN NPU가 Event Tensor에서 위치를 추론했으며,
C의 Tracking·Servo·Laser Interlock이 해당 좌표를 사용했다.
```

금지:

```text
NPU 단독으로 모든 물체를 분류했다.
레이저 포인터를 학습했다.
카메라 밖의 표적까지 자동 탐색한다.
C Event 입력 전체가 실시간으로 통합됐다.   // INPUT_SRC=0 데모일 때
```

---

## 2. B가 오기 전에 가능한 작업

| 순서 | 작업 | B 필요 | 보드 필요 | 완료 기준 |
|---:|---|---|---|---|
| 1 | 새 ELF로 STEP 1~7 재시험 | 아니오 | 예 | STEP 6 tick가 0이 아니고 최종 PASS |
| 2 | Servo/Laser 안전 Bring-up 계획 확인 | 아니오 | 예 | SW1 DOWN에서 Laser OFF, 축 방향·Limit 확인 |
| 3 | PC Webcam 캡처와 HSV Overlay | 아니오 | 아니오 | Marker present/center가 화면에 표시됨 |
| 4 | 64x64x2 Tensor 실시간 생성 | 아니오 | 아니오 | B Reference와 byte-for-byte 비교 |
| 5 | PC→Zybo 전송 방식 Benchmark | 아니오 | 예 | 실제 전송 FPS·오류율 기록 |
| 6 | PS 연속 추론 App 작성 | 아니오 | 일부 | 반복 Tensor에서 x/y/score Telemetry 확인 |
| 7 | 현재 `model_v04_demo` 로 Live Smoke Test | 아니오 | 예 | 성능 판정이 아니라 Data Path 확인 |
| 8 | B 전달물 자동 반영 절차 준비 | 아니오 | 아니오 | Weight 교체 명령과 회귀 순서 준비 |
| 9 | 최종 영상 Shot List와 안전 순서 준비 | 아니오 | 아니오 | §12 체크리스트 준비 |

### 2.1 지금 하면 안 되는 작업

- C 승인 전 CR A-004 코드를 먼저 구현
- C 소유 `rtl/event/**`, `rtl/control/**` 수정
- B 결과를 기다리며 A 실시간 App 작업까지 중단
- 현재 v03 Live 결과를 새 모델 성능으로 기록
- Laser를 처음부터 연결·Arm한 상태로 디버깅

---

## 3. 먼저 닫을 기존 보드 시험

현재 첫 보드 시험은 STEP 6 Global Timer tick가 0이어서 FAIL이었다. `usleep(1)` 초기화가 들어간
새 ELF로 다시 실행한다.

### 3.1 산출물 확인

```bash
cd /home/nslee/workspace_ondevice_3/NPU_Project
md5sum results/npu_soc_cfull.bit results/npu_test.elf
```

Bitstream은 CR A-003 정식 전 기능판을 사용한다. ELF는 타이머 수정 뒤 재빌드된 파일이어야 한다.
정확한 현재 지문은 `docs/integration_manifest.md`와 `docs/PHASE4_BOARD_TEST_GUIDE.md`를 정본으로
삼고, 서로 다르면 시험을 시작하지 않는다.

### 3.2 판정

UART에서 다음을 확인한다.

```text
STEP 1 VERSION = 0x4E500101
STEP 2 Register 전부 OK
STEP 3 8192 byte 적재 OK
STEP 4 x=36 y=28 score=43 cycle=125845
STEP 5 32회 실패 0
STEP 6 INT8/FP32 tick > 0, us 숫자 출력
STEP 7 C 통합 감지, LASER_EN=0
최종 결과 PASS
```

이 결과는 B 새 모델 성능과 무관한 A/C 기반 확인이다. B가 늦어도 먼저 끝낼 수 있다.

---

## 4. 실시간 Camera 입력의 현실

### 4.1 Zybo USB에 Webcam만 꽂는 경로

현재 App은 bare-metal standalone이고 UVC Webcam Driver가 구현돼 있지 않다. 따라서 Webcam을
Zybo USB에 연결한다고 자동으로 Frame을 읽을 수 없다. 내일 시연 전에 새 bare-metal USB/UVC
Stack까지 만드는 경로는 우선순위가 아니다.

### 4.2 권장 경로

Webcam은 PC에 연결하고 PC Python이 다음을 담당한다.

```text
Camera Capture
Color Presence Gate
Previous/Current Frame Difference
64x64x2 INT8 Tensor 생성
화면 Overlay
Zybo로 Tensor 전송
Zybo 결과 수신 및 Log
```

Zybo는 다음을 담당한다.

```text
Tensor 수신
SCORE_TH 정책
AXI Tensor 적재
PL NPU 추론
C Tracking/Safety 상태 읽기
결과 Packet 회신
```

### 4.3 Qt는 지금 만들지 않는다

내일용 UI는 OpenCV 창 하나와 Terminal Log면 충분하다.

```text
화면: Camera Frame + Color Box + NPU x/y + valid + score + FPS
로그: Board 연결, Frame seq, cycle, Servo, Laser state
```

Qt5 Dashboard는 통합과 검증이 끝난 뒤 `docs/MONITORING_APP_IMPLEMENTATION_GUIDE.md`대로 만든다.
지금 Qt부터 만들면 Camera/Transport/Firmware 실패 원인을 UI 문제와 분리하기 어렵다.

---

## 5. PC→Zybo 전송 선택

### 5.1 UART 대역폭

Tensor 한 장은 8,192 byte다. 8-N-1 직렬 전송은 byte당 10 bit가 필요하다.

| Baud | Tensor payload만 보낸 이론 최소시간 | 이론 최대 FPS | 판정 |
|---:|---:|---:|---|
| 115,200 | 약 0.711 s | 약 1.4 | 부드러운 추적 불가 |
| 460,800 | 약 0.178 s | 약 5.6 | 축소 시연 후보 |
| 921,600 | 약 0.089 s | 약 11.2 | 우선 시험 후보 |

Header, CRC, ACK, OS scheduling을 포함하면 실제값은 더 낮다. 지원 Baud와 실제 오류율을 반드시
측정한다. `921600`을 문서 숫자만 보고 보장값으로 쓰지 않는다.

### 5.2 하루 시연 권장 우선순위

1. UART `921600` Binary Full Tensor를 먼저 시험한다.
2. 불안정하면 Zero가 많은 Tensor를 Sparse/RLE로 전송한다.
3. Ethernet/lwIP는 기존 기반이 있을 때만 선택한다.
4. 115200은 Control/Telemetry 또는 최저속 Smoke Test에만 쓴다.

### 5.3 UART 사용 주의

동일 UART를 Binary Tensor와 사람이 읽는 `xil_printf`가 동시에 사용하면 Packet이 깨진다.
Live App에서는 Board 응답도 구조화된 Binary Packet으로 보내고 PC가 사람이 읽는 Log로 바꾼다.
VS Code Serial Monitor와 Python App을 동시에 열지 않는다.

### 5.4 최소 Packet 제안

정확한 byte order와 CRC는 구현 시 한 번 동결한다.

```text
Host -> Board
MAGIC(4) | VERSION(1) | FLAGS(1) | SEQ(4) | LEN(2) | PAYLOAD | CRC32(4)

FLAGS bit0 = color_present
FLAGS bit1 = reset_sequence
PAYLOAD    = 8192-byte signed INT8 CHW Tensor

Board -> Host
MAGIC(4) | VERSION(1) | STATUS(1) | SEQ(4)
| valid(1) | x(1) | y(1) | score(1) | cycles(4)
| servo_pos_stat(4) | control_stat(4) | CRC32(4)
```

필수 동작:

- 길이/CRC 오류 Frame은 NPU에 넣지 않는다.
- Sequence가 건너뛰면 PC에 표시한다.
- Timeout 시 `SCORE_TH=127` 상태로 Fail-closed한다.
- 재연결 뒤 Servo/Laser를 자동 Arm하지 않는다.

---

## 6. PC Camera/Tensor Reference

새 알고리즘을 임의로 만들지 말고 B의 최종 V06 Reference 함수를 그대로 재사용한다.

### 6.1 Frame 처리 순서

```text
1. current BGR Frame 획득
2. 공통 HSV 함수로 color_present와 Marker center 계산
3. previous/current Gray Frame Difference 계산
4. Positive/Negative Channel 생성
5. 64x64로 동일 Binning/Resize
6. signed INT8 Clamp
7. HWC 검증 뒤 NPU용 CHW byte 배열 생성
8. Tensor와 color_present를 같은 SEQ로 전송
9. previous = current 갱신
```

### 6.2 반드시 확인할 것

- Channel 0 = Positive, Channel 1 = Negative
- NPU byte order = CHW
- 좌표 domain = 0..63
- Camera 화면 좌표와 NPU x/y Overlay 축이 뒤집히지 않음
- 첫 Frame은 이전 Frame가 없으므로 추론하지 않음
- Frame drop이 발생하면 previous/current index를 Log에 남김
- Train/Validation과 Runtime의 Color/Frame Difference 함수가 동일함

### 6.3 DEMO 전처리 후보

B의 정식 Event-only 위치 후보가 실패하고 `DEMO_BLUE_01`만 살려야 할 때만 Color Masked Event를
사용한다.

```text
Color Mask를 조금 확장
→ 두 Event Channel에서 Mask 밖을 0
→ 기존 TinyCNN 입력
```

이 경우 B가 동일 전처리로 다시 학습·Validation해야 한다. Runtime에서만 Mask를 추가하면
Train/Runtime 분포가 달라지므로 금지한다.

---

## 7. PS 연속 추론 App

### 7.1 기존 App과 분리

`sw/npu_test.c`는 보드 자체시험 정본으로 유지한다. Live 코드는 별도 App/Source로 만든다.

권장 이름:

```text
sw/live_tracker.c
sw/live_protocol.h
tools/live_demo/camera_sender.py
tools/live_demo/protocol.py
```

### 7.2 초기화

```text
1. NPU VERSION 0x4E500101 확인
2. INPUT_SRC=0 설정
3. HW_START_EN=0 확인
4. Servo enable 정책 적용
5. Laser Arm은 0 유지
6. Packet Parser와 CRC 초기화
7. normal_score_th는 B 전달값으로 설정
```

### 7.3 Frame Loop

```text
Packet 수신/검증

if color_present == 0:
    SCORE_TH = 127
else:
    SCORE_TH = normal_score_th

npu_run(tensor, 8192, timeout, &result)
0x58 SERVO_POS_STAT 읽기
0x5C CONTROL_STAT 읽기
결과 Packet 회신
```

`color_present=0`이어도 Frame 절차를 수행해 C가 invalid update와 freshness를 받게 한다. 단순히
NPU 실행을 멈추면 C의 Target Timeout 의미가 달라질 수 있다.

### 7.4 Data Path Smoke Test

B 최종 포장본을 기다리지 말고 현재 `model_v04_demo_masked_radius1_x1` 으로 먼저 다음만 확인한다.

```text
PC SEQ와 Board SEQ 일치
8192-byte Tensor CRC 일치
NPU DONE 도달
cycle=125845 유지
x/y/score가 Packet으로 돌아옴
color_present=0에서 valid=0
C 상태 Register가 읽힘
```

여기서 위치 정확도는 판정하지 않는다. 목적은 실시간 배선과 Protocol 검증이다.

---

## 8. B가 성공했을 때 반영 순서

B가 `PASS` 또는 승인한 `DEMO_ONLY` Package를 보내면 다음 순서로만 반영한다.

```text
1. ZIP / Manifest / SHA-256 검증
2. MODEL / WEIGHT / GOLDEN / TESTVEC 버전 일치 확인
3. Weight와 scales 교체
4. tools/pack_weights.py
5. tools/gen_requant_tv.py
6. tools/gen_test_tensor_c.py test_vectors/case00
7. tools/gen_int8_weights_c.py
8. tools/dump_fp32_weights.py
9. RTL case00/01/02 전체 회귀
10. sw make test / make arm
11. A+C 전 기능 Bitstream/XSA/ELF 재생성
12. 보드 자체시험
13. Live App 시험
```

Weight만 바뀌어도 Golden과 ELF를 반드시 함께 갱신한다. 옛 `.bit/.elf` 조합을 섞지 않는다.

---

## 9. B가 실패했을 때 A가 직접 진행하는 순서

### 9.1 먼저 받아야 하는 것

B에게 결과 문장만 받지 말고 다음을 받는다.

```text
V06 구현 commit 또는 ZIP + SHA-256
Train/Validation Manifest
R0~R3 checkpoint
평가 JSON
per-frame prediction CSV
Color Gate 공통 함수
Frame Difference/Tensor 생성 함수
학습/평가 실행 명령
```

현재 공개 B 저장소 `main`은 A가 확인한 시점에 `f779043`으로, V06 구현과 R0~R3 근거가 아직
올라오지 않았다. 이 상태에서는 A가 같은 학습을 재현할 수 없다.

### 9.2 직접 재학습할 Dataset 범위

```text
표적             유일한 무광 파란 Marker 1개
배경             실제 시연 장소의 단순 고정 배경
카메라           고정 또는 Servo 이동 뒤 안정화
표적 움직임      slow / medium
동일 파란 물체   없음
레이저           OFF
Split            Session 단위 Train/Validation 분리
```

기존 외부 Test 540개는 직접 재학습할 때도 사용 금지다.

### 9.3 직접 재학습 후보

시간상 다음 순서만 쓴다.

1. R1/v03 Init + exact label
2. R1 결과에 RTL-aware QAT
3. 실패 원인이 방해 Event로 확인된 경우에만 Color Masked Event + 재학습

Random/Soft/다수 Learning Rate Grid를 다시 돌리지 않는다.

### 9.4 직접 판정

```text
Color Gate TPR/FPR
INT8 Cell Accuracy
위치 error histogram
position p95
FP32/INT8 Agreement
fixed/settled 조건별 결과
연속 3회 중심 Lock 안정성
```

`median=0`만으로 통과시키지 않는다. 큰 오차가 Servo를 반대 방향으로 움직이게 만들 수 있으므로
p95와 실패 Frame를 반드시 본다.

---

## 10. 모델이 끝까지 실패할 때의 정직한 비상안

### 10.1 비상안 A — 축소 Profile 재검증

R1이 `fixed + slow/medium + 단순 배경`에서는 통과하는지 먼저 본다. 통과하면 이 범위로만
시연하고 `DEMO_ONLY`라고 기록한다.

### 10.2 비상안 B — Color Masked Event

Color Gate로 얻은 Mask 밖 Event를 제거한 뒤 같은 NPU에 넣는다. NPU 좌표가 Servo 명령의
권위로 남고 A/C RTL은 유지된다. 다만 Color 위치 정보가 전처리에 포함되므로 발표에서 이를
명확히 밝힌다.

### 10.3 비상안 C — 기능 증명과 Live Tracking을 분리

위 두 안도 실패하면 영상은 다음처럼 분리할 수 있다.

1. Zybo NPU가 Golden Tensor를 bit-exact 추론하는 장면
2. C Servo/Laser Safety가 검증 좌표에 반응하는 장면
3. PC Color Tracker가 실제 Marker를 추적하는 장면

이것은 통합 실패를 숨기는 방식이 아니다. `Live Camera → NPU → Servo/Laser` 완전 통합을
달성했다고 주장할 수 없는 마지막 보고 방식이다. PC Color 중심을 Servo로 직접 보내면서 NPU가
추적했다고 말하면 안 된다.

---

## 11. Servo/Laser 안전 Bring-up

순서를 바꾸지 않는다.

```text
1. SW1 Laser Arm DOWN
2. Servo 전원·GND·정격 확인
3. Laser 대신 LED 또는 논리 상태로 시험
4. Camera Head 축 방향 확인
5. Laser Head 축 방향 확인
6. Safe Limit 안에서만 이동 확인
7. target_valid=0에서 이동 Hold와 Laser OFF 확인
8. 잘못된/가장자리 좌표에서 Laser OFF 확인
9. 중심 좌표 3회 연속에서만 Lock 확인
10. E-stop과 Arm LOW 재무장 확인
11. 실제 Laser는 마지막에 짧게 연결
```

실제 Laser를 사용할 때는 사람·반사면·카메라 센서를 향하지 않도록 하고 C가 보낸 정격/Class
근거와 보드 가이드의 안전 절차를 따른다.

---

## 12. 최종 시연 영상 Shot List

### Shot 1 — 버전과 보드 정상

- VERSION `0x4E500101`
- 자체시험 최종 PASS
- 실제 CPU/NPU latency 숫자

### Shot 2 — 안전 기본값

- SW1 DOWN
- `LASER_EN=0`
- E-stop/Arm 상태 표시

### Shot 3 — 표적 없음

- 화면에 파란 Marker 없음
- `color_present=0`, `valid=0`
- Servo Hold, Laser OFF

### Shot 4 — 표적 진입

- 파란 Marker가 FOV 안으로 들어옴
- Color Box와 NPU x/y 표시
- Camera Head가 중앙으로 추적

### Shot 5 — 조준

- NPU 좌표가 중심 근처에서 연속 안정
- Laser Head 목표/현재 위치 표시
- 안전 Gate 통과 뒤 Laser 또는 대체 LED 활성

### Shot 6 — 표적 제거/E-stop

- Marker 제거 즉시 valid 해제
- Laser OFF
- E-stop 또는 Arm DOWN 동작 확인

영상 Overlay에 최소 다음을 남긴다.

```text
frame_seq, color_present, npu_valid, x, y, score,
NPU cycle/latency, camera pan/tilt, laser pan/tilt, LASER_EN
```

---

## 13. Go / No-Go 체크리스트

### GO

```text
[ ] 새 ELF STEP 1~7 PASS
[ ] 실시간 Packet CRC/SEQ 안정
[ ] Color Gate가 시연 환경에서 안정
[ ] Runtime Tensor가 B Reference와 일치
[ ] INT8 위치 p95가 승인 범위 안
[ ] Servo 축과 Safe Limit 실측 완료
[ ] Laser OFF 기본값과 E-stop 확인
[ ] 최종 `.bit/.elf/weight` 버전 짝 확인
```

### NO-GO

다음 중 하나면 실제 Laser 시연을 진행하지 않는다.

```text
NPU가 가끔 반대편 Cell을 반복 출력
Color Gate와 NPU Frame SEQ 불일치
Servo 축 방향 또는 Limit 미확정
LASER_EN이 SW1 DOWN에서 1
UART Packet 손상인데 CRC/재동기화 없음
새 Weight와 Golden/ELF 버전 불일치
```

No-Go여도 LED 대체 시연과 기능별 검증 영상은 촬영할 수 있다.

---

## 14. 오늘의 실제 작업 순서

```text
GATE 1  새 ELF로 기존 보드 STEP 1~7 완전 PASS
GATE 2  PC Camera + Color Gate + Tensor Preview 완성
GATE 3  UART 고속 Binary 전송 Benchmark
GATE 4  PS live_tracker 반복 추론 + Telemetry
GATE 5  현재 v03로 A→C Data Path Smoke Test, Laser는 OFF
GATE 6  B 모델 도착 시 Weight/Golden 전량 교체와 전체 회귀
GATE 7  Servo 실측, LED Interlock 시험
GATE 8  최종 장면에서만 Laser 연결 및 영상 촬영
```

B가 늦어도 GATE 1~5와 GATE 7의 안전 준비까지 진행할 수 있다. B 결과가 오면 GATE 6만
갈아 끼우도록 작업 경계를 유지한다.
