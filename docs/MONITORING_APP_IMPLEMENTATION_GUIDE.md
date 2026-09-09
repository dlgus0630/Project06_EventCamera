# NPU 통합 모니터링 앱 구현 가이드

> 상태: **설계 가이드만 작성 — 구현은 최종 통합·보드 검증 완료 후 착수**
> 대상: PC에서 실행되는 Python 데스크톱 앱
> 권장 UI: **PySide6(Qt 6) + Qt Widgets**
> 원칙: 앱은 관찰·명령·기록 도구이며 하드웨어 안전 인터록을 우회하지 않는다.

---

## 1. 착수 조건

아래가 끝나기 전에는 GUI 코드를 만들지 않는다.

| 선행 항목 | 완료 기준 |
|---|---|
| `model_v04` | B 재학습 전달물 A 검수 및 RTL/CPU Golden 일치 |
| A+C 전 기능 보드 시험 | `npu_soc_cfull.bit`에서 STEP 1~6 재판정 |
| PS→PL Event Bridge | 640×480 Frame Difference Event를 C `src_*`로 전달 |
| 연속 실행 펌웨어 | 한 번 실행 후 종료하지 않고 프레임 단위 추론 반복 |
| 상태 Register | `0x58 SERVO_POS_STAT`, `0x5C CONTROL_STAT` 구현 |
| Telemetry 계약 | 프레임 번호·좌표·score·valid·gate·servo·interlock 상태 정의 |
| 안전 실측 | C V02의 Servo 방향/한계, 전원, 레이저 정격·Class 회신 |

앱부터 만들면 현재의 단발성 `npu_test.elf` 출력만 예쁘게 보여 주게 되고,
실제 카메라→NPU→제어 경로와 다시 연결해야 한다.

---

## 2. 기술 선택

### 2.1 결론

```text
UI           PySide6 + Qt Widgets
카메라       OpenCV VideoCapture
배열/영상    NumPy
제어·상태    pySerial (UART)
대용량 입력  Ethernet 또는 Zybo PS 로컬 카메라 처리
기록         OpenCV VideoWriter + CSV/JSONL
```

Qt와 코어 라이브러리 중 하나를 고르는 구조가 아니다. 카메라·Tensor·통신·Gate·기록을
Qt와 무관한 Python 모듈로 만들고, Qt는 그 모듈을 호출해 화면에 표시한다.

Qt5/PyQt5 신규 착수는 피한다. 이 앱은 새 프로젝트이므로 공식 Python Binding인
PySide6를 쓴다. 복잡한 애니메이션이 필요 없으므로 QML보다 Qt Widgets가 구현·디버깅이
단순하다.

현재 개발 PC에는 `numpy`와 `pyserial`만 있고 `PySide6`, `opencv-python`,
`pyqtgraph`는 설치되어 있지 않다. 시스템 Python을 건드리지 말고 별도 venv를 쓴다.

```bash
python3 -m venv .venv-monitor
source .venv-monitor/bin/activate
python -m pip install pyside6 opencv-python numpy pyserial
```

`pyqtgraph`는 실시간 score/latency 그래프가 꼭 필요할 때만 추가한다.

---

## 3. 데이터 흐름

권장 최종 구조:

```text
USB Webcam 640×480 YUYV 30 FPS
  -> CameraSource
  -> FrameDifference (Positive/Negative)
  -> Event/Tensor Transport
  -> Zybo PS -> PS→PL FIFO Bridge -> C event_adapter/accumulator
  -> A NPU
  -> C tracking/interlock
  -> Telemetry UART
  -> PC Monitoring App
```

카메라를 PC에 연결하면 PC가 원본 화면을 바로 표시하고, Zybo에는 Ethernet으로
Tensor/Event를 보낸다. 카메라를 Zybo USB에 연결하면 PS가 Frame Difference를 만들고
PC 앱에는 결과와 축소 Preview만 보낸다. 최종 배선이 확정되면 둘 중 하나만 정본으로 남긴다.

### 3.1 UART 제한

`8192 byte × 30 FPS = 245,760 byte/s`다. 115200 UART의 8-N-1 실효 상한은 약
11,520 byte/s라 Tensor를 UART로 실시간 전송할 수 없다.

```text
UART     작은 명령 + Telemetry + 로그 전용
Ethernet Tensor/Event/Preview 같은 대용량 전송
```

---

## 4. 권장 폴더 구조

```text
monitor_app/
├── pyproject.toml
├── README.md
├── app.py
├── core/
│   ├── camera.py          # OpenCV 수집, FPS/해상도 확인
│   ├── event_tensor.py    # 이전/현재 Frame 차분, HWC 64×64×2
│   ├── board_link.py      # UART 명령·Telemetry, Ethernet 입력
│   ├── protocol.py        # Packet/JSONL schema와 CRC
│   ├── temporal_gate.py   # SCORE_TH + N/R 상태기계
│   ├── telemetry.py       # Board 상태 Data Class
│   ├── recorder.py        # MP4 + CSV/JSONL 동기 기록
│   └── safety.py          # UI 명령 허용 목록, fail-closed 검사
├── ui/
│   ├── main_window.py
│   └── widgets/
└── tests/
    ├── test_event_tensor.py
    ├── test_protocol.py
    ├── test_temporal_gate.py
    └── test_record_replay.py
```

`core/`는 Qt를 import하지 않는다. 나중에 GUI 없이 자동 회귀나 CLI Recorder에서도
같은 코드를 재사용할 수 있어야 한다.

---

## 5. Board Telemetry 계약

UART는 사람이 읽는 자유 형식 문장 대신 프레임당 JSONL 한 줄을 권장한다.

```json
{"type":"frame","seq":123,"ms":4100,"x":36,"y":28,"score":87,
 "valid":1,"gate_count":3,"gate_pass":1,"cycle":125845,
 "pan1":128,"tilt1":128,"pan2":130,"tilt2":127,
 "armed":0,"estop":0,"laser":0,"fault":0}
```

필수 규칙:

- `seq`는 부팅 후 단조 증가한다.
- 한 줄은 256 byte 이하로 유지한다.
- 숫자 단위와 signed/unsigned를 문서에 고정한다.
- 파싱 실패 한 줄은 버리고 다음 줄에서 복구한다.
- 앱 연결이 끊겨도 보드 제어·안전 동작은 계속 독립적으로 동작한다.
- 최종적으로 CRC가 필요한 binary protocol로 바꿔도 `Telemetry` Data Class는 유지한다.

### 5.1 PC→Board 명령

허용 후보:

```text
START_CAPTURE / STOP_CAPTURE
SET_SCORE_TH
SET_GATE_N / SET_GATE_R
SET_CAMERA_PAN_TILT
SET_LASER_HEAD_PAN_TILT
CLEAR_FAULT          (안전 조건이 만족될 때만)
REQUEST_STATUS
```

금지:

```text
FORCE_LASER_ON
IGNORE_ESTOP
BYPASS_INTERLOCK
SAFE_LIMIT 범위 밖 Servo 명령
```

앱의 ARM 표시는 상태 확인용이다. 물리 SW1과 NC E-stop, FPGA `laser_interlock`이
항상 최종 권위를 가진다.

---

## 6. 화면 구성

한 화면에 다음만 배치한다.

| 영역 | 표시/조작 |
|---|---|
| Camera | 원본 영상, 정답/예측 십자선, 8×8 Grid |
| Event | Positive/Negative Tensor 또는 합성 Heatmap |
| NPU | x/y, score, valid, cycle, latency, FPS |
| Gate | SCORE_TH, N/R, 연속 count, pass/reset 원인 |
| Servo | PT#1/PT#2 명령·현재 위치, Limit 상태 |
| Safety | SW1, E-stop, arm_seen_low, fault, laser 상태 |
| Control | Capture 시작/정지, 안전 범위 내 수동 Pan/Tilt |
| Record | MP4/CSV/JSONL 동시 녹화, 파일 경로·경과 시간 |
| Log | UART 원문, 오류와 reconnect 횟수 |

레이저 상태는 색만으로 표현하지 말고 `OFF / BLOCKED / ARMED / ON / FAULT` 문자열을
같이 표시한다.

---

## 7. Thread 모델

Qt UI Thread에서 카메라 read나 Serial read를 직접 하지 않는다.

```text
UI Thread       Widget 갱신·버튼 처리만
Camera Worker   Frame capture / preview
Board Worker    UART read/write / reconnect
Recorder Worker 영상·CSV 기록
```

Worker는 Qt Signal로 immutable snapshot을 UI에 전달한다. 화면 갱신은 최대 30 FPS로
제한하고, 처리 지연 시 오래된 Preview는 버리되 Board 결과/로그는 버리지 않는다.

현재 `sw/cpu_baseline.c`는 내부 static buffer를 사용하므로 PC reference inference를
앱에 넣을 경우 한 전용 Worker에서만 호출한다.

---

## 8. 녹화 형식

최종 시연에서 영상과 수치가 같은 프레임임을 증명할 수 있어야 한다.

```text
session_YYYYMMDD_HHMMSS/
├── camera.mp4
├── telemetry.jsonl
├── result.csv
├── config.json
└── uart_raw.log
```

`config.json` 필수값:

```text
bitstream md5 / ELF md5 / model version / B commit / C commit
SCORE_TH / N / R / SAFE_LIMIT / camera FPS / resolution
app version / start UTC / serial port
```

---

## 9. 구현 순서

1. `core.protocol` + 녹화/재생 테스트
2. 저장된 UART 로그를 재생하는 가짜 BoardLink
3. Camera Preview + Overlay
4. 실제 UART Telemetry 읽기
5. 안전한 Pan/Tilt 명령
6. Ethernet/Event 입력 연동
7. 영상·Telemetry 동시 녹화
8. 실제 보드 30분 안정성 시험

처음부터 실보드에 의존하지 말고 저장 로그 재생 모드가 먼저 돌아야 한다.

---

## 10. 완료 기준

```text
[ ] 앱 없이도 보드 안전 동작 가능
[ ] 카메라 30 FPS에서 UI 멈춤 없음
[ ] UART disconnect/reconnect 자동 복구
[ ] x/y/score/cycle과 Board UART 원문 일치
[ ] 0x58/0x5C 상태와 화면 표시 일치
[ ] 물리 E-stop 동작 시 1 Frame 이내 UI FAULT 표시
[ ] 앱에서 Interlock 우회 불가능
[ ] 30분 실행 중 Frame seq 누락률·로그 누락 측정
[ ] MP4와 JSONL Frame 번호 동기화
[ ] Record/Replay로 동일 Overlay 재현
```

최종 영상은 원본 화면, 예측 좌표, Servo/laser 상태, `model/bitstream` 버전을 한 화면에
보이게 하고 실제 광원 시험은 C V02 안전 측정과 팀 승인 이후에만 한다.

---

## 11. 기술 문서

- Qt for Python / PySide6: <https://doc.qt.io/qtforpython-6/>
- Qt 5.15 지원 상태: <https://www.qt.io/blog/extended-security-maintenance-for-qt-5.15-begins-may-2025>
- OpenCV `VideoCapture`: <https://docs.opencv.org/4.x/d8/dfe/classcv_1_1VideoCapture.html>
- pySerial API: <https://pyserial.readthedocs.io/en/latest/pyserial_api.html>
