# B V04 연속 프레임 전달물 A 독립 검증

> 검증일: 2026-08-28
> 요청서: `A_TO_B_V04_REQUEST_001.md`
> 수신본: `b_to_a_temporal_sequences_v03_001/` (비공개, Git 추적 제외)
> 모델: `model_v03 / weight_v03 / golden_v03 / testvec_v03`

## 1. 무결성·계약 검증

| 항목 | 결과 |
|---|---:|
| 통합 Manifest NPZ | 540 |
| 실제 NPZ | 540 |
| 개별 파일 SHA-256 / 크기 | **540/540 일치** |
| NPZ shape / dtype | **540/540 `(64,64,2)` / `int8`** |
| Session/summary JSON SHA-256 | **12/12 일치** |
| B 회신·승인 문서 SHA-256 | **2/2 일치** |
| 무표적 / 표적 | 270 / 270 |
| 시퀀스 | 무표적 3 + 표적 3 |
| 프레임 연속성 | 6개 모두 `1..90`, step 1 |
| 표적 좌표·Heatmap Mapping | **270/270 일치** |
| Manifest validation 오류 | 0 |

실제 `captured_at_utc` 인접 간격 중앙값은 시퀀스별 32~33 ms였다.
최소/최대는 17~50 ms 범위이며 순서 역전은 0건이다. B 회신의
`인접 두 프레임 차분 / nominal 33.333 ms`와 일치한다.

압축 ZIP 자체는 수신 폴더에 없으므로 ZIP 바이트 해시
`27623a2641b7746c9da8cabc1241a7af30f8c28c32b3d056c38ac5bf92a00cf1`은
재계산하지 못했다. 대신 압축 해제된 실제 NPZ·metadata·문서를 Manifest의
개별 SHA-256으로 전수 대조했다.

## 2. A INT8 경로 독립 추론

현재 `sw/cpu_baseline.c`를 shared library로 빌드하고, B HWC NPZ를 NPU 계약인
CHW로 변환해 540개를 전수 실행했다. `cpu_baseline.c`는 case00/01/02에서
Golden과 21 check bit-exact가 별도로 확인된 경로다.

| 항목 | A 실측 |
|---|---:|
| 무표적 `score > 0` | **246/270** |
| 표적 `score > 0` | **270/270** |
| 표적 정답 Cell 완전 일치 | **22/270** |
| 표적 Euclidean 위치 오차 중앙값 | **16.0 px** |
| 표적 Euclidean 위치 오차 평균 | **15.847 px** |
| 표적 Euclidean 위치 오차 최대 | **40.0 px** |
| 표적 score > 무표적 score AUC | **0.724465** |

Score 분포:

| 구분 | min | median | max |
|---|---:|---:|---:|
| 무표적 연속 270 | 0 | 31.0 | 127 |
| 표적 연속 270 | 2 | 63.5 | 127 |

## 3. 시간축 게이트 탐색

진단용 후보 정의:

```text
valid = score > SCORE_TH
이전 예측과 Chebyshev 거리 <= R 이면 연속 count 증가
count >= N 이면 gate 통과
```

`SCORE_TH 0..127`, `N 2..20`, `R={0,8,16,24,32}`를 전수 탐색했다.
실용 범위 `N<=10`에서는 무표적 3시퀀스를 모두 차단하면서 표적 3시퀀스를
모두 통과시키는 조합이 없었다. 전체 범위에서 조건을 만족한 것은
`SCORE_TH=34, N=20, R>=16`뿐이었고, 표적 최초 통과 프레임이
`22 / 76 / 79`라 두 시퀀스는 약 2.5~2.6초가 걸렸다. 추적용으로 부적절하다.

이 탐색은 아직 구현되지 않은 PS 게이트의 후보 진단이며 최종 알고리즘 확정값이 아니다.

## 4. 판정

```text
[PASS] B V04 전달물 무결성·형식·연속성
[PASS] 승인서 정정본 및 Event Window 회신 수신
[완료] A_TO_B_V04_REQUEST_001 전달 요청
[FAIL] model_v03 무표적 억제 및 새 연속 표적 위치 일반화
[필요] 별도 Train/Validation 세션을 사용한 model_v04 재학습
```

V04의 540개는 문서에 `재학습 금지`가 명시된 외부 평가 데이터다.
`model_v04`의 Train/Validation이나 checkpoint 선택에 넣지 않고 최종 외부
평가에만 사용한다.
