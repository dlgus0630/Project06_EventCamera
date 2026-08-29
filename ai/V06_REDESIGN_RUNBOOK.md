# V06 A/C 보존형 재촬영·학습 Runbook

근거: `A_TO_B_V06_AC_PRESERVING_MODEL_REDESIGN_001`

## 0. 현재 상태

```text
기존 17,616 Frame 원본/previous-current 쌍  없음
V06 채택 Train Session                     9 (필수 7 + Cell/속도 보완 2)
V06 Train raw/pair/eligible                 2,550 / 2,541 / 2,506
Target Cell coverage                       64 / 64
Camera-motion Target Train/Validation      2 / 0
Validation                                 다른 설치·시간으로 촬영 대기
외부 Test 540                              잠금 유지, 실행 금지
```

V06에서는 촬영 중 HSV·Event·Argmax 조건으로 Frame을 버리지 않는다. `s`를 눌러 시작한
뒤 모든 Frame을 lossless PNG, index, timestamp, SHA-256과 함께 저장하고 NPZ는 이후
Offline Builder가 만든다. 카메라 밝기·색상 보정은 기본적으로 적용하지 않는다.

## 1. 촬영 행동

- 파란 Label Marker가 붙은 흰 물체가 실제 Target이다. 레이저 점은 사용하지 않는다.
- 같은 색/면적의 다른 파란 물체를 장면에 두지 않는다.
- Target Session에서는 마커가 화면 밖으로 나가지 않게 하고 8x8 Cell 전체를 골고루 지난다.
- `slow`, `medium`, `fast`를 명확히 나누되 fast에서도 마커가 심하게 흐려지지 않게 한다.
- 손은 Target 방해물로 나와도 된다. 손만 있는 장면은 No-target Session으로 따로 찍는다.
- Pan/Tilt proxy는 카메라를 일정하게 회전한다. 심하게 흔들지 말고 Manifest에
  `handheld_proxy`를 사용한다.
- Validation은 Train과 다른 시간에 카메라/배경/표적을 다시 설치한 뒤 촬영한다.

## 2. 필수 Session

모든 Session은 우선 300 Frame을 권장한다. Cell이나 속도 구간이 비면 해당 Session만
추가한다.

| ID | Split | GT | Camera | 내용 |
|---|---|---:|---|---|
| `v06_tp_t1_train` | train | 1 | fixed | 수평·수직, 방해물 없음 |
| `v06_tp_t2_train` | train | 1 | fixed | 대각·속도 변화, 손/흰 물체 |
| `v06_tp_t3_train` | train | 1 | pan_tilt/proxy | 느림·중간, 정적 배경 |
| `v06_tp_t4_train` | train | 1 | pan_tilt/proxy | 속도 변화, 손/그림자/배경 변화 |
| `v06_tp_t1_val` | validation | 1 | fixed | T1 재설치 |
| `v06_tp_t2_val` | validation | 1 | fixed | T2 재설치 |
| `v06_tp_t3_val` | validation | 1 | pan_tilt/proxy | T3 재설치 |
| `v06_tp_t4_val` | validation | 1 | pan_tilt/proxy | T4 재설치 |
| `v06_nt_n1_train` | train | 0 | fixed | 손+흰 물체 움직임 |
| `v06_nt_n2_train` | train | 0 | fixed | 그림자+조명+배경+복수 물체 |
| `v06_nt_n3_train` | train | 0 | pan_tilt/proxy | 카메라 이동, 파란 표적 없음 |
| `v06_nt_n1_val` | validation | 0 | fixed | N1 재설치 |
| `v06_nt_n2_val` | validation | 0 | fixed | N2 재설치 |
| `v06_nt_n3_val` | validation | 0 | pan_tilt/proxy | N3 재설치 |

## 3. 촬영 명령 예시

Target fixed Train 예시:

```bash
.venv/bin/python ai/collect_v06_session.py \
  --session-id v06_tp_t1_train \
  --capture-split train \
  --target-present-ground-truth 1 \
  --camera-motion fixed \
  --motion-speed-bin medium \
  --environment-note "TP-T1 fixed horizontal vertical no distractor" \
  --frame-count 300
```

No-target moving Validation 예시:

```bash
.venv/bin/python ai/collect_v06_session.py \
  --session-id v06_nt_n3_val \
  --capture-split validation \
  --target-present-ground-truth 0 \
  --camera-motion handheld_proxy \
  --motion-speed-bin medium \
  --environment-note "no blue target; camera motion and background motion" \
  --frame-count 300
```

창에서 `s`를 누르면 저장이 시작된다. 시작 뒤 `q`를 누르면 지금까지 저장한 Frame을
버리지 않고 조기 완료한다.

## 4. Offline Builder

촬영이 끝난 각 Session에 대해 실행한다.

```bash
.venv/bin/python ai/build_v06_dataset.py ai/v06_raw_private/v06_tp_t1_train
```

Builder는 exact Argmax를 저장 Gate로 쓰지 않는다. 제외 가능 사유는 Label 검출 실패,
Frame 손상/누락, timestamp 역전, 형식 오류, 완전히 관측 불가능한 Target Event뿐이다.

## 5. Validation 및 학습 순서

```text
1. Validation 원본으로 Color Gate confusion matrix 작성
2. Dataset/Session 누수와 fixed/moving·Cell·속도 분포 확인
3. R0 Random exact / R1 v03 exact 학습과 Pareto 보존
4. R0/R1 Train split으로 target-only 및 target+motion-negative QAT scale 비교
5. R2 Random soft+QAT 학습
6. Pareto checkpoint의 FP32/INT8 연속 Validation
7. Color/normal_score_th/checkpoint/dataset SHA Lock
8. A가 checkpoint 회신 확인
9. 그 뒤에만 Test/FINAL 여부 판단
```

외부 Test 540과 새 Test는 1~8 단계에서 사용하지 않는다.
