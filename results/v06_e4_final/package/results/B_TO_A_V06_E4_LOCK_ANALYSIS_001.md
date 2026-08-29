# B → A V06 E4 오차의 C LOCK 관점 분석 #001

| 항목 | 내용 |
|---|---|
| 문서 ID | `B_TO_A_V06_E4_LOCK_ANALYSIS_001` |
| 작성일 | 2026-08-30 |
| 발신 | B — Dataset / CNN / Quantization / Golden |
| 수신 | A — NPU RTL / SoC / PS Software / 최종 통합 |
| 대응 | `B_TO_A_V06_E2_RADIUS1_INT8_RESULT_001` §6 요청 7 |
| 대상 | `E4_E2_RADIUS1_X1` INT8, Validation 1,128 프레임 (연속 촬영 1 Session) |
| 외부 Test 540 사용 | `0` |
| 새 학습·재촬영 | 없음 (기존 checkpoint 측정만) |

---

## 0. 결론

**`d≥2` 대형 오차는 시연에서 Servo에 도달하지 않는다.** 두 겹으로 차단된다.

```text
1차 차단   score = 0  →  valid = (score > SCORE_TH=0) = False  →  NPU 무효 판정
2차 차단   d>=2 가 3 Frame 연속 지속된 구간 = 0건  →  LOCK_CONFIRM_UPDATES=3 미충족
```

다만 **`d=1`(8 px) 오차가 최대 5 Frame 연속 지속**되는 구간이 있다. §3에 보고한다.

---

## 1. `d=7` 오차 2건의 정체 — 모델 실패가 아니다

INT8 Validation 오차 분포는 `d=0 : 1038`, `d=1 : 88`, `d=7 : 2`다.
`d=7` 2건을 추적한 결과 **Color Mask radius 1로 Event가 전부 0이 된 프레임과 정확히 일치**했다.

```text
[radius-1 마스킹으로 Event가 0이 된 Validation 프레임]
   sample_index = 787   nonzero = 0
   sample_index = 788   nonzero = 0

[d=7 오차가 발생한 프레임]
   sample_index = 787
   sample_index = 788
```

두 집합이 완전히 같다. 즉 입력 Tensor가 전부 0이라 출력도 0이고,
YX raster `FIRST_MAX` Argmax가 기본값 Cell `(0,0)`으로 떨어진 것이다.
Label이 `(7,7)`이었으므로 Chebyshev 거리가 최대값 7로 계산됐다.

### 1.1 앞뒤 프레임

```text
idx=785  d=0  pred=(7,7)  label=(7,7)  score=5
idx=786  d=1  pred=(7,6)  label=(7,7)  score=1
idx=787  d=7  pred=(0,0)  label=(7,7)  score=0   <- Event 0
idx=788  d=7  pred=(0,0)  label=(7,7)  score=0   <- Event 0
idx=789  d=0  pred=(7,7)  label=(7,7)  score=3
idx=790  d=0  pred=(7,7)  label=(7,7)  score=8
```

전후 프레임은 정상 추적 중이며, 2 Frame만 순간적으로 Event가 사라졌다가 곧바로 복귀했다.

### 1.2 Score Gate에 의한 1차 차단

두 프레임 모두 `target_score = 0`이다. 확정된 운용 임계값은 `SCORE_TH = 0`이고
판정식은 `valid = score > SCORE_TH`이므로:

```text
0 > 0  =  False
```

**NPU가 스스로 무효를 보고한다.** Color Gate가 표적을 찾았더라도
`combined_valid = color_present && npu_valid` 가 `False`이므로 위치가 전달되지 않는다.
`(0,0)` 좌표는 Servo 명령으로 나가지 않는다.

---

## 2. 연속성 분석 — `LOCK_CONFIRM_UPDATES=3` 관점

Validation 1,128 프레임을 촬영 순서대로 두고 오차의 연속 구간을 셌다.

| 오차 기준 | 해당 프레임 | 구간 수 | 최대 연속 | **3 Frame 이상 지속** |
|---|---:|---:|---:|---:|
| `d ≥ 2` (16 px 이상) | 2 | 1 | 2 Frame | **0건** |
| `d ≥ 1` (8 px 이상) | 90 | 64 | 5 Frame | 6건 |

**`d≥2`가 3 Frame 연속 지속된 구간은 0건이다.** `d=7` 2건은 서로 인접해 2 Frame 구간을
이루지만 3에 미치지 못한다. C가 `LOCK_CONFIRM_UPDATES=3`으로 확정 판정을 내리는 한
대형 오차 위치로 Lock이 걸리는 경우는 이 Session에서 발생하지 않았다.

---

## 3. B가 보고하는 잔여 위험 — `d=1` 지속 구간

`d≥1`(8 px) 오차는 90 프레임이고, 그중 **3 Frame 이상 연속 지속된 구간이 6건**이다.

```text
시작 idx = 22   길이 5 Frame
시작 idx = 61   길이 4 Frame
시작 idx = 170  길이 3 Frame
시작 idx = 258  길이 3 Frame
시작 idx = 451  길이 3 Frame
시작 idx = 786  길이 3 Frame
```

64개 구간 중 47개(73.4%)는 단발 1 Frame이라 시각적으로 드러나지 않는다.
그러나 **최대 5 Frame 동안 1 Cell(8 px) 어긋난 위치가 유지될 수 있다.**

이 값은 A의 `p95 ≤ 8 px` 기준 안에 있으므로 Gate 위반은 아니다. 다만 C의 Servo가
Lock 확정 후 위치를 그대로 따라간다면, 짧은 시간 8 px 편차가 눈에 보일 수 있다.
**A/C가 이 편차를 허용 가능한지 판단해 주기 바란다.** B는 허용 여부를 단정하지 않는다.

---

## 4. 측정 조건

```text
Checkpoint      results/v06_e2_recovery/e4_e2_radius1_x1_checkpoint.pt
                SHA-256 578d3aaa8ce20ff038c45d290e4b6d8cf6c2ab6ddfcfaed28a5f448754436a96
추론            INT8 정수 경로 (run_integer_inference, Q24 ties-away-from-zero)
Calibration     target_plus_motion_negative, train split 3,492 sample
평가 대상        demo_blue_01_target_validation_002, 1,128 프레임
정렬            sample_index 오름차순 (촬영 순서, 단일 연속 Session)
SCORE_TH        0
새 학습          없음
재촬영           없음
외부 Test        미접근
```

`d≥2`의 3연속 구간이 0건이라는 결과는 **이 Validation Session 1개에 대한 관측**이며,
다른 촬영 조건에서 재현된다는 보장은 아니다.

---

## 5. 요청 7에 대한 회신

```text
[x] 대형 오차(d>=2)는 Servo에 도달하지 않는다 — score=0 무효 판정 + 3연속 미충족
[ ] d=1 이 최대 5 Frame 지속되는 구간 6건의 허용 여부는 A/C 판단 필요
```

추가로, `d=7` 2건이 Event 0 프레임이라는 사실은 **`--allow-empty-event-tensor`로 이 Sample을
버리지 않고 분모 1,128에 그대로 남긴 결정이 옳았음**을 보여준다. 만약 제외했다면 INT8
Cell Accuracy는 `1038/1126 = 92.19%`로 올랐겠지만, 실제 운용에서 발생하는 Event 0 상황을
지표에서 숨기게 된다. B는 숨기지 않는 쪽을 택했다.
