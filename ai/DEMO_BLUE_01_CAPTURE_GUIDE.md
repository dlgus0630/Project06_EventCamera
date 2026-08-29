# DEMO_BLUE_01 촬영 가이드 — DEMO_ONLY

근거: `A_TO_B_V06_LOCALIZATION_DIAGNOSTIC_001` §6

## 0. 적용 범위

기존 범용 V06은 필수 진단 결과 `NEED-STRUCTURE-CR`이다. 이 촬영은 그 결과를
일반 모델로 통과시키기 위한 추가 촬영이 아니라, 상위 지침이 별도로 허용한 하루 시연용
`DEMO_BLUE_01`이다. 통과해도 파일과 발표에 반드시 `DEMO_ONLY`라고 쓴다.

```text
정식 model_v04 FINAL 승격       금지
외부 Test 540 사용              금지
A/C RTL·Register·Tensor·CNN 변경 금지
레이저                         OFF
```

## 1. 촬영 전 물리 설정

1. 표적은 **무광 단색 파란 Label 1개**가 붙은 흰 물체를 쓴다. 흰 물체와 손은
   화면에 나와도 되지만 Label을 가리면 안 된다.
2. 화면 안에 다른 파랑·청록 물체, 파란 옷/장갑, 파란 반사광을 전부 치운다.
3. 이번 촬영의 배경은 **무광 흰색으로 고정**한다. 주름·무늬·유광 반사가 없는 흰 종이
   또는 흰 보드를 쓰고, 배경이 하얗게 날아가지 않도록 균일하게 밝힌다. 베이지색 배경과
   섞어 촬영하지 않는다.
4. 조명과 카메라는 촬영 중 움직이지 않는다. 자동 보정을 새로 적용하지 않고 현재의
   선명한 원본 설정을 유지한다. 카메라 고정 후 책상을 건드리지 않는다.
5. Marker 면은 카메라와 최대한 평행하게 둔다. 찌그러진 사다리꼴이나 반사가 생기지
   않게 한다.
6. Preview의 `marker_area`가 **900~2500**이고 `OK`가 녹색으로 보이도록 거리만
   조절한다. 기존 진단에서 과도하게 큰 Marker는 위치 성능이 나빴으므로 3000 이상은
   피한다.
7. 파란 Label 전체가 항상 화면 안에 있어야 한다. 가장자리 Cell에서도 Label을
   반쯤 잘라 넣지 않는다.

## 2. Target Train — 먼저 촬영

```bash
PYTHONPATH=ai ./.venv/bin/python ai/collect_v06_session.py \
  --session-id demo_blue_01_target_train_001 \
  --capture-split train \
  --target-present-ground-truth 1 \
  --camera-motion fixed \
  --motion-speed-bin medium \
  --profile-id DEMO_BLUE_01 \
  --environment-note "DEMO_ONLY matte single blue marker, matte white fixed background, fixed even light, slow-medium guided 64-cell scan, laser OFF" \
  --frame-count 1800 \
  --guide-balanced-cells \
  --guide-cell-goal 20 \
  --guide-area-minimum 900 \
  --guide-area-maximum 2500
```

창이 열리면 다음 순서로 행동한다.

1. 저장 전에는 Marker를 자홍색 `NEXT=(x,y)` Cell 중앙에 놓는다.
2. `color=1`, 현재 `cell=(x,y)`가 `NEXT`와 같고, `marker_area ... OK`가 녹색인지
   확인한 뒤 `s`를 한 번 누른다.
3. 시작 후에는 자홍색 Cell이 다음 칸으로 바뀔 때마다 그 칸으로 Marker 중심을
   천천히 옮긴다. 안내 순서는 좌→우, 다음 줄 우→좌의 뱀 모양이라 갑자기 화면
   반대편으로 점프할 필요가 없다.
4. 한 Cell에서 다음 Cell까지 약 **0.3~0.5초**에 이동한다. 순간이동하거나 빠르게
   흔들지 않는다. 너무 오래 정지하면 Event가 사라지므로 완전 정지는 하지 않는다.
5. 각 Cell 안에서는 지름이 Cell 폭의 약 1/3인 작은 원 또는 짧은 `+` 모양을 한 번
   그리며 움직인다. Marker 중심은 해당 Cell 밖으로 크게 벗어나지 않게 한다.
6. 손은 흰 물체의 뒤/아래를 잡는다. 손가락으로 Label을 가리거나 Label 앞을
   가로지르지 않는다.
7. `cells=64/64` 이후에도 `min=20/20`이 될 때까지 같은 방식으로 자홍색 Cell을
   따라간다. 프로그램은 고정 1,800 Frame을 모두 저장하며 안내 수치로 Frame을
   버리지 않는다.
8. 촬영 중 잠깐 실수해도 멈춰 선별하지 않는다. `q`는 카메라 단절 같은 비상 조기
   종료에만 쓴다.

## 3. No-target Train

파란 Marker를 장면 밖으로 완전히 치운 뒤 실행한다.

```bash
PYTHONPATH=ai ./.venv/bin/python ai/collect_v06_session.py \
  --session-id demo_blue_01_notarget_train_001 \
  --capture-split train \
  --target-present-ground-truth 0 \
  --camera-motion fixed \
  --motion-speed-bin medium \
  --profile-id DEMO_BLUE_01 \
  --environment-note "DEMO_ONLY no blue target, matte white fixed background, empty scene then non-blue hand and white carrier, laser OFF" \
  --frame-count 600
```

- Frame 0~299: 아무것도 움직이지 않는 동일 배경.
- Frame 300~599: 파란 Label을 제거한 흰 물체와 손만 천천히 움직인다.
- 파란 물체나 파란 화면/휴대전화가 한 번이라도 들어오면 안 된다.

## 4. Validation — Train과 분리

Train 촬영을 모두 끝낸 뒤 카메라 프로그램을 닫는다. 5분 이상 간격을 두고 흰 물체와
배경을 내려놓았다가 다시 설치한다. 위치·시간이 다른 연속 Session이어야 하며,
Validation을 본 뒤 Train Frame을 추가 선별하지 않는다.

Target Validation:

```bash
PYTHONPATH=ai ./.venv/bin/python ai/collect_v06_session.py \
  --session-id demo_blue_01_target_validation_001 \
  --capture-split validation \
  --target-present-ground-truth 1 \
  --camera-motion fixed \
  --motion-speed-bin medium \
  --profile-id DEMO_BLUE_01 \
  --environment-note "DEMO_ONLY independent validation, matte single blue marker, reinstalled matte white fixed background, fixed even light, laser OFF" \
  --frame-count 1200 \
  --guide-balanced-cells \
  --guide-cell-goal 12 \
  --guide-area-minimum 900 \
  --guide-area-maximum 2500
```

No-target Validation:

```bash
PYTHONPATH=ai ./.venv/bin/python ai/collect_v06_session.py \
  --session-id demo_blue_01_notarget_validation_001 \
  --capture-split validation \
  --target-present-ground-truth 0 \
  --camera-motion fixed \
  --motion-speed-bin medium \
  --profile-id DEMO_BLUE_01 \
  --environment-note "DEMO_ONLY independent no-target validation, matte white fixed background, non-blue hand and white carrier, laser OFF" \
  --frame-count 600
```

Validation 행동은 Train과 같되 동작을 외우거나 Train Frame을 흉내 내지 않는다. Target
Validation도 64 Cell을 새로 한 번씩 차근차근 훑는다.

## 5. 화면을 보며 즉시 지킬 기준

| 표시 | 해야 할 행동 |
|---|---|
| `color=0` | 시작 전이면 Label 정면·조명·거리를 조절한다. 시작 후면 Label을 가리지 않았는지 확인하고 계속 저장한다. |
| `marker_area <900` | 표적을 조금 가까이 가져온다. |
| `marker_area >2500` | 표적을 조금 멀리 보낸다. |
| `cell != NEXT` | 자홍색 Cell 중앙으로 천천히 이동한다. |
| Cell 경계 | 경계에 머물지 말고 다음 Cell 중앙까지 이동한다. |
| 그림자 | 조명을 옮기지 말고 손 위치만 낮춰 Label 위 그림자를 없앤다. |
| 손 노출 | 허용. 단, Label 가림·파란 장갑·빠른 손 흔들기는 금지. |
| 아무것도 비추지 않음 | No-target Session에서만 허용. Target Session에서는 금지. |

## 6. 촬영 뒤 판정 순서

1. 네 Session의 원본 Color/`frames.json`/Previous-Current index/SHA를 보존한다.
2. 네 Session을 Offline Builder로 한 번씩 변환한다. Argmax를 저장 Gate로 쓰지 않는다.
3. Train/Validation 누수 0과 Target 64/64 Cell을 확인한다.
4. Color Gate를 먼저 평가한다: TPR `>=95%`, FPR `<=1%`.
5. 허용 후보는 D0(R1/v03 init + exact)와 D1(D0 + RTL-aware QAT) 두 개뿐이다.
6. 별도 Validation에서 INT8 Cell `>=90%`, p95 `<=8 px`, FP32→INT8 drop
   `<=2pp`, 3회 Lock 오동작 `0`을 모두 확인한다.
7. 하나라도 실패하면 외부 Test를 열지 않고 `FAIL-LOCALIZE` 또는
   `NEED-STRUCTURE-CR`을 유지한다.

촬영을 잘 지켜도 통과를 보장할 수는 없다. 현재 구조의 단순 조건 실측이 60.93%였기
때문이다. 이 가이드는 마지막 지침이 허용한 범위에서 데이터 혼입·Cell 불균형·Marker
크기·빠른 움직임을 최대한 줄이는 절차다.
