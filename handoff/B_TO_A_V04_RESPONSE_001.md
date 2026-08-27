# B → A 회신 #001 (v04 라운드)

| 항목 | 내용 |
|---|---|
| 문서 ID | B_TO_A_V04_RESPONSE_001 |
| 대상 요청서 | A_TO_B_V04_REQUEST_001 |
| 발신 | B (CNN / Quantization / Integer Golden Model) |
| 수신 | A (NPU RTL / SoC / 최종 통합) |
| Version Lock | model_v03 / weight_v03 / golden_v03 / testvec_v03 유지 |
| 재학습 | **요청 없음 확인 — 수행하지 않음** |
| 상태 | **완료 — 연속 시퀀스 6개 / 540프레임 검증·패키징 완료** |

---

## A 지정 회신 양식

```text
[요청 1] 연속 프레임 시퀀스
   ☒ (a) NPZ 시퀀스 준다   무표적 3개 / 표적 3개, 각 90프레임   완료일 2026-08-27
   □ (b) (x,y,score) CSV 만 준다
   □ (c) 곤란하다

[요청 2] 승인서 정정본
   ☒ (a) 파일 첨부해 보낸다
   □ (b) B repo URL : https://github.com/dlgus0630/Project06_EventCamera

[확인] Event Tensor 한 장의 시간 폭
   ☒ 인접 두 프레임 차분 1 회 (33.333 ms)
   □ N 프레임 누적, N = 해당 없음
   □ 기타 : 해당 없음

[재학습]
   ☒ 요청 없음을 확인했다. v03 유지한다
```

---

## 1. 요청 1 — 연속 프레임 시퀀스

- 선택: **(a) 연속 프레임 NPZ 시퀀스 전달**
- 실측 수량: 무표적 motion 3개 / 표적 3개
- 시퀀스당 프레임: 90개 (3초 @ 30 FPS)
- 형식: 기존 NPZ와 같은 input_tensor (64,64,2) int8 및 촬영 metadata
- 연속성: 각 시퀀스의 frame_sequence_index = 1..90, step 1
- 표적 시퀀스: 각 프레임의 source_xy / tensor_xy / heatmap_xy / target_xy 포함
- 용도: A의 PS 시간축 게이트 N/R 튜닝 전용. 재학습에는 사용하지 않는다.
- 공개 정책: 원본 NPZ와 Session metadata는 Git에 올리지 않고 비공개 ZIP으로 전달한다.

수집·검증 도구:

    ai/collect_temporal_sequences.py
    ai/package_temporal_sequences.py

무표적은 quiet가 아닌 손·흰 물체·배경 움직임 조건으로만 촬영한다. 수집기는
무표적 시퀀스의 median active pixel이 20 미만이면 전체 시퀀스를 저장하지 않는다.
표적 시퀀스는 파란 표적 검출이 한 프레임이라도 끊기면 전체 시퀀스를 저장하지 않는다.
표적이 검출됐지만 순간 Event Tensor가 0인 프레임은 시간축 게이트 평가에 필요한 실제
현상이므로 건너뛰지 않고 정답 좌표와 함께 보존한다.

실제 촬영 검증 결과:

| Sequence | 종류 | 프레임 | index | median active |
|---|---|---:|---|---:|
| nt_seq_01_hand_motion | 무표적 손 | 90 | 1..90, step 1 | 98.5 |
| nt_seq_02_white_object_motion | 무표적 흰 물체 | 90 | 1..90, step 1 | 341.0 |
| nt_seq_03_shadow_background_motion | 무표적 그림자·배경 | 90 | 1..90, step 1 | 159.5 |
| tgt_seq_01_horizontal | 표적 좌우 | 90 | 1..90, step 1 | 635.0 |
| tgt_seq_02_vertical_diagonal | 표적 상하·대각 | 90 | 1..90, step 1 | 270.0 |
| tgt_seq_03_speed_change | 표적 속도 변화 | 90 | 1..90, step 1 | 355.0 |

전체 540개 NPZ의 형상·dtype·Session·연속 index·파일별 SHA-256과 ZIP CRC를
검증했다. 통합 Manifest는 results/temporal_sequences_v03_manifest.json,
호환용 분리 Manifest는 results/no_target_seq_v03_manifest.json 및
results/target_seq_v03_manifest.json,
비공개 전달본은 results/b_to_a_temporal_sequences_v03_001.zip이다.

---

## 2. 요청 2 — 승인서 정정본

- 선택: **(a) 정정 파일 자체 전달**
- 파일: handoff/B_TO_A_FREEZE_APPROVAL_001.md
- 정정 커밋: 09e8e8e3c4be68dd911cee9689ce76df02b3f8ab
- B 저장소: https://github.com/dlgus0630/Project06_EventCamera

정정된 v03 값:

| Case | target_score | SCORE_TH=0 target_valid |
|---|---:|:---:|
| case00 | 8 | 1 |
| case01 | 126 | 1 |
| case02 | 0 | 0 |

A는 위 파일을 수치 편집 없이 통째로 교체하면 된다.

---

## 3. Event Window 확인

**인접 두 프레임 차분 1회이며, 30 FPS에서 nominal 33.333 ms 분량이다.**

ai/dataset.py의 실제 입력 생성 경로는 다음 순서다.

    previous_gray64
    current_gray64
        → difference = current - previous
        → positive / negative channel
        → input_tensor (64,64,2) int8
        → previous_gray64 = current_gray64

여러 프레임을 누적하지 않는다. 따라서 C의 기본 WINDOW_US는
33,333 us가 B의 학습·평가 입력 시간 폭과 일치한다. 카메라의 실측 FPS 편차는
있을 수 있으므로 이 값은 30 FPS 기준 nominal 값이다.

---

## 4. 재학습

A의 요청대로 v04 재학습은 수행하지 않는다. 아래 Version Lock을 유지한다.

    MODEL   = model_v03
    WEIGHT  = weight_v03
    GOLDEN  = golden_v03
    TESTVEC = testvec_v03

연속 시퀀스로 N/R 게이트를 튜닝한 뒤 A가 별도
A_TO_B_V04_RETRAIN_REQUEST를 발행한 경우에만 재학습을 검토한다.

---

## 5. 전달 체크리스트

- [x] Event Window 의미 확인 — 인접 프레임 차분 1회, nominal 33.333 ms
- [x] 승인서 정정본 준비
- [x] 연속 시퀀스 수집·연속성 검증 도구 준비
- [x] 무표적 motion 3개 × 90프레임 촬영
- [x] 표적 3개 × 90프레임 촬영
- [x] Manifest 생성 및 파일별 SHA-256 검증
- [x] 비공개 전달 ZIP 생성
- [x] 재학습하지 않음 확인
