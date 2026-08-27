# v04 연속 프레임 시퀀스 촬영 Runbook

목적은 A의 PS 시간축 게이트 N/R 튜닝용으로, 학습 데이터 추가나 v04 재학습이 아니다.
카메라 기본 자동 제어를 유지하며 별도 색 보정을 적용하지 않는다.

## 공통 규칙

- 640×480, 30 FPS, Event threshold 8
- 시퀀스당 90프레임
- Preview에서 S를 누른 다음 3초 동안 움직임을 계속 유지
- frame_sequence_index는 저장 파일에서 1..90으로 자동 기록
- 중간 프레임을 건너뛰거나 표적 존재 조건이 바뀌면 시퀀스 전체를 저장하지 않음
- 원본 NPZ·Session JSON·Audit 이미지는 공개 Git에 올리지 않음

## 1. 무표적 motion 3개

파란 라벨을 화면에서 완전히 치운다.

### 1-1 손 움직임

    ./.venv/bin/python ai/collect_temporal_sequences.py \
      --kind no-target --sequence-id nt_seq_01_hand_motion --frames 90 \
      --device 2 --capture-split test \
      --environment-note "no target; continuous hand motion; temporal gate evaluation only"

### 1-2 파란 라벨 없는 흰 물체 움직임

    ./.venv/bin/python ai/collect_temporal_sequences.py \
      --kind no-target --sequence-id nt_seq_02_white_object_motion --frames 90 \
      --device 2 --capture-split test \
      --environment-note "no target; continuous white object motion; temporal gate evaluation only"

### 1-3 그림자·배경 움직임

    ./.venv/bin/python ai/collect_temporal_sequences.py \
      --kind no-target --sequence-id nt_seq_03_shadow_background_motion --frames 90 \
      --device 2 --capture-split test \
      --environment-note "no target; continuous shadow and background motion; temporal gate evaluation only"

무표적 시퀀스는 median active pixel이 20 미만이면 motion 부족으로 자동 거부된다.

## 2. 표적 3개

파란 라벨이 붙은 흰 물체를 사용한다. 손이 나와도 괜찮지만 파란 라벨을 가리지 않는다.

### 2-1 좌우 이동

    ./.venv/bin/python ai/collect_temporal_sequences.py \
      --kind target --sequence-id tgt_seq_01_horizontal --frames 90 \
      --device 2 --capture-split test \
      --environment-note "blue target; continuous horizontal motion; temporal gate evaluation only"

### 2-2 상하·대각 이동

    ./.venv/bin/python ai/collect_temporal_sequences.py \
      --kind target --sequence-id tgt_seq_02_vertical_diagonal --frames 90 \
      --device 2 --capture-split test \
      --environment-note "blue target; continuous vertical and diagonal motion; temporal gate evaluation only"

### 2-3 속도 변화·정지 직전 움직임

    ./.venv/bin/python ai/collect_temporal_sequences.py \
      --kind target --sequence-id tgt_seq_03_speed_change --frames 90 \
      --device 2 --capture-split test \
      --environment-note "blue target; continuous speed variation; temporal gate evaluation only"

파란 표적 검출이 한 프레임이라도 끊기면 해당 시퀀스는 자동 거부된다. 표적이
검출됐지만 순간 Event Tensor가 비는 프레임은 시간축의 실제 현상이므로 건너뛰지 않고
정답 좌표와 함께 보존한다. 이 시퀀스는 재학습에 사용하지 않는다.

## 3. Manifest·비공개 ZIP 생성

6개 시퀀스 촬영이 끝난 후 실행한다.

    ./.venv/bin/python ai/package_temporal_sequences.py

정상 결과:

    [PASS] target sequences: 3
    [PASS] no-target motion sequences: 3
    [PASS] contiguous NPZ frames: 540
    [PASS] frame_sequence_index step=1 / NPZ checksum / ZIP CRC

생성물:

- results/temporal_sequences_v03_manifest.json
- results/no_target_seq_v03_manifest.json
- results/target_seq_v03_manifest.json
- results/b_to_a_temporal_sequences_v03_001.zip

ZIP은 A에게 비공개로 직접 전달한다. Manifest와 회신 문서만 Git에 올릴 수 있다.
