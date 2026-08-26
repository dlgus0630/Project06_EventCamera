# B → A 회신 #001 — v03 잔여 요청 조치

| 항목 | 내용 |
|---|---|
| 문서 ID | `B_TO_A_V03_RESPONSE_001` |
| 대상 요청서 | `A_TO_B_V03_REQUEST_001` (2026-08-26) |
| 발신 | B (CNN / Quantization / Integer Golden Model) |
| 수신 | A (NPU RTL / SoC / 통합 / PS 소프트웨어) |
| 작성일 | 2026-08-27 |
| Base Spec | `TEAM_COMMON_AI_INTEGRATION_SPEC` v1.5 |
| Version Lock | `model_v03 / weight_v03 / golden_v03 / testvec_v03` 유지 |
| 상태 | **요청 1·2 조치 완료, AUC 진단 회신 완료** |

이번 조치는 원본 진단 Dataset 전달과 문서 수치 정정이다. 모델 재학습, Quantization,
Weight, Golden, Test Vector 및 공통 인터페이스 변경은 없다. 공통 지침 §13에 따라 네
Version은 증가시키지 않는다.

## 1. 요청 1 — 무표적 NPZ 전달

### 1.1 전달 파일

```text
results/b_to_a_no_target_v03_001.zip
size_bytes = 1071214
sha256     = 070e9029088772817b4a63d5a7a39a3d0aa66daa7a6f01750bf6e9b2d77b6523
entries    = 457
delivery   = A에게 별도 비공개 전달 (공개 Git 제외)
```

```text
b_to_a_no_target_v03_001.zip
├─ ai/no_target_samples_v03/
│  ├─ sample_000001.npz ... sample_000450.npz  (원본 NPZ 450개)
│  └─ session_*.json                            (촬영 Session 6개)
└─ results/no_target_v03_manifest.json          (파일별 SHA-256·통계)
```

- NPZ 450개는 재인코딩하지 않고 수집 원본 바이트 그대로 넣었다.
- Event Tensor와 촬영 metadata의 불필요한 공개를 막기 위해 ZIP 자체는 Git에서 제외하고
  A에게 직접 전달한다. Git에는 생성·검증 코드, Manifest와 본 회신만 기록한다.
- Dataset content SHA-256은
  `058fd754bd554b52ecd01af47aae71b3ee3282aa35be5dcc8a95a1bcb6896a65`다.
- Split은 Train/Validation/Test `250/100/100`, Session은 `2/2/2`다.
- 형식 검증, 활성 픽셀 재계산, Session/Split 일치 및 ZIP 무결성을 모두 통과했다.
- RGB Audit 이미지는 A 요청 대상이 아니므로 포함하지 않았다. NPZ 내부의
  `audit_image_relative_path`는 B의 로컬 육안 검수 이력이다.

### 1.2 Tensor 형식

| 항목 | 값 |
|---|---|
| NPZ key | `input_tensor` |
| 저장 Shape/Layout | `(64,64,2)` / HWC logical |
| Dtype | signed INT8 저장, 실제 Event Count 범위 `0~127` |
| Channel | `0=Positive`, `1=Negative` |
| Frame | `640×480`, 30 FPS |
| Event noise threshold | `8` |
| NPU 입력 변환 | `np.transpose(input_tensor, (2,0,1))` 후 CHW flatten |

파일별 Session, Split, Event Count, Active Pixel Count와 SHA-256은
`results/no_target_v03_manifest.json`을 정본으로 사용한다.

## 2. 요청 2 — 승인서 §1-4 수치 정정

`handoff/B_TO_A_FREEZE_APPROVAL_001.md` §1-4를 다음 v03 실측값으로 정정했다.

| Case | v03 `target_score` | `SCORE_TH=0`의 `target_valid` |
|---|---:|:---:|
| `case00` | `8` | `1` |
| `case01` | `126` | `1` |
| `case02` | `0` | `0` |

정정 Commit:

```text
09e8e8e3c4be68dd911cee9689ce76df02b3f8ab
[B][DOC] Correct v03 golden case scores
```

예시 수치만 정정했으며 승인 판정은 변경하지 않았다.

## 3. 회신 — AUC 원인 진단

### 3.1 무표적 촬영 조건

- 표적/무표적 모두 `/dev/video2`, `640×480`, 30 FPS, Event threshold `8`을 사용했다.
- 카메라 제어는 `locked=false`로, 밝기·노출·화이트밸런스·채도 등을 강제로 보정하지
  않고 제조사 자동 제어를 사용했다.
- 무표적은 별도 Session에서 표적을 제거하고 quiet와 motion으로 나눠 촬영했다.
  Motion에는 손, 케이블, 막대, 비파란 물체 움직임을 의도적으로 포함했다.
- 카메라를 의도적으로 흔드는 조건은 넣지 않았지만 물리 고정 상태를 수치로 기록하지
  않았고, 표적/무표적은 독립 Session이므로 완전히 동일한 설치·조명이라고 단정하지 않는다.

실제 NPZ의 Active Pixel/Event Count를 재계산한 결과다. Event Count는 두 polarity
channel의 64×64 Count 합이다.

| Dataset/Split | Sample | Active Pixel 평균 | Event Count 평균 | Event Count 중앙값 | Event Count P90 |
|---|---:|---:|---:|---:|---:|
| 표적 Train | 1,152 | 76.336 | 1,463.472 | 938.0 | 3,133.9 |
| 무표적 Train | 250 | 324.564 | 9,477.280 | 7,468.5 | 20,484.7 |
| 표적 Validation | 256 | 65.547 | 1,238.473 | 779.0 | 2,610.5 |
| 무표적 Validation | 100 | 228.740 | 4,955.750 | 4,210.5 | 11,132.1 |
| 표적 Test | 256 | 66.875 | 1,107.258 | 678.5 | 2,330.5 |
| 무표적 Test | 100 | 446.190 | 13,776.330 | 12,436.0 | 28,580.8 |

따라서 A가 제시한 원인 (a), 즉 표적/무표적 간 Event 밀도 분포 불일치는 실제로
존재한다. 특히 무표적 motion 장면을 강하게 구성해 무표적 입력이 표적 입력보다 훨씬
조밀하다.

### 3.2 학습셋 Negative 포함 여부

**포함했다.** 모델 학습 DataLoader에는 표적 Train 1,152개와 무표적 Train 250개가
들어갔다. 다만 학습 단계별 영향은 다음처럼 다르다.

| 단계 | Negative | `localization_weight` | `score_weight` | Negative의 실제 Gradient 영향 |
|---|---:|---:|---:|---|
| 1. 위치 backbone | 250 | 2.0 | 0.0 | 없음 |
| 2. gentle score 규제 | 250 | 2.0 | 0.01 | 있음, 매우 약함 |

따라서 원인 (b)를 “Negative가 전혀 없었다”로 정의하면 해당하지 않는다. 그러나
1단계에서는 Negative가 loss에 기여하지 않았고 2단계 가중치도 작아, 무표적 억제
학습이 위치 학습보다 매우 약했다. 참고로 INT8 Activation Scale Calibration은 규격에
기록한 대로 `train_target` 1,152개만 사용했다.

### 3.3 Objectness 손실항 유무

별도 Class/Objectness head는 추가하지 않았다. 고정된 Conv4 8×8 Heatmap에 다음 항을
함께 적용한 `HybridDetectionLoss`를 사용했다.

- 표적: 정답 Cell 위치 Cross Entropy
- 표적 score: 정답 Cell logit이 positive margin보다 커지도록 규제
- 무표적 score: Heatmap max logit이 negative margin보다 작아지도록 규제

최종 2단계 설정은 `localization_weight=2.0`, `score_weight=0.01`,
`positive_margin=1.0`, `negative_margin=0.25`다. 즉 objectness 성격의 score 항은
있지만 별도 head가 아니며 가중치가 매우 작다.

### 3.4 B 판정

현재 AUC 0.2972의 근거는 다음 두 가지가 함께 작용한 것으로 판단한다.

1. 무표적 motion Dataset의 Event 밀도가 표적 Dataset보다 현저히 높은 분포 차이
2. 별도 objectness head 없이 작은 score weight로만 Negative를 억제한 학습 조건

스크립트의 AUC 부호 오류나 Negative 완전 부재는 아니다. A 요청대로 현재는 재학습하지
않고 v03 Weight/Golden을 유지한다. A의 N프레임 연속·위치 반경 R 시간 일관성 Gate
실측 결과를 먼저 기다린다.

## 4. A 요청 양식 회신

```text
[요청 1] 무표적 데이터셋
   ☑ NPZ 전달   □ heatmap CSV 전달   □ 촬영 조건만 기술   □ 곤란

[요청 2] 승인서 §1-4 수치 정정
   ☑ 완료 (commit: 09e8e8e3c4be68dd911cee9689ce76df02b3f8ab)

[회신] AUC 진단
   1) 무표적 촬영 조건 : 동일 카메라/기본 설정, 독립 Session. Motion을 의도적으로
      강하게 구성해 표적 Dataset보다 Event 밀도가 높음.
   2) 학습셋 negative 포함 여부 : 포함. Train 250개. 1단계 영향 없음,
      2단계 score_weight=0.01로 약하게 반영.
   3) objectness 손실항 유무 : 별도 head 없음. 동일 Heatmap의 positive/negative
      max-score margin 항은 있음.
```

## 5. A 확인 요청

1. 보충 ZIP SHA-256 및 457개 Entry 확인
2. Manifest의 파일별 SHA-256과 NPZ 원본 대조
3. A INT8 정수 경로로 무표적 score 분포 독립 재현
4. N프레임 연속·위치 반경 R Gate 실측 결과 회신
5. 시간축 Gate로도 해결되지 않을 때만 별도 v04 재학습 요청 여부 판단
