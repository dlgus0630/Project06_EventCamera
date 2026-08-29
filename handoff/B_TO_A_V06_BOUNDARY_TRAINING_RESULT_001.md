# B → A V06 Boundary-aware Training 결과 회신 #001

## 1. 최종 판정

- [ ] PASS-FP32-PTQ
- [ ] PASS-FP32-QAT
- [x] FAIL-BOUNDARY-X1
- [ ] FAIL-INT8
- [ ] BLOCKED-SHA-MISMATCH
- [ ] BLOCKED-EXECUTION

- 최종 판정: `FAIL-BOUNDARY-X1`
- 실패 항목: Validation exact Cell Accuracy `77.5709% < 90%`
- 외부 Test 540 access count: `0`
- 추가 Candidate: `0`
- INT8/PTQ/QAT: FP32 Gate FAIL로 미실행

## 2. 승인·실행 추적

- A 승인서: `handoff/A_TO_B_V06_BOUNDARY_TRAINING_APPROVAL_001.md`
- A 승인서 SHA-256: `5f32025c7e22ffcf2144aa2c707992612e57526ea9d390bc139fdda8d6d1a179`
- B 승인 기준 commit: `eefda0774d99d3d948557aaeb10a6525598c61c0`
- B 실행 증거 commit: `4fd892a63084f31b226ca15da8f1bd2462159fe1`
- 실행 시작: `2026-08-29T22:05:06+09:00`
- 실행 종료: `2026-08-29T22:14:28+09:00`
- 실행 명령: `handoff/B_TO_A_V06_BOUNDARY_TRAINING_COMMAND_001.txt`
- 실행 명령 SHA-256: `b2f05e4df898e73e561c274557f3c1b5299a4693d1f1bf396547f0aa6d838e06`
- 실행 exit code: `0`

## 3. 동결 SHA 확인

| 대상 | SHA-256 | 결과 |
|---|---|---|
| Dataset Manifest | `519f254ad1117b845ecce62accabc0f2d05897f9cceac45ef6fcef4c45f2b895` | PASS |
| Frozen Split | `85881a95914736f777c6f0f892d9749fcf7fb0c29422b2d87e7139e23c4b2bec` | PASS |
| Color Mask Config | `379a19068efc7e70db3d6f781006a7c526cda94af55e74b9188b5ffa510c51eb` | PASS |
| model_v03 Init | `7592abb6ee06a3b41650e8013aefc4f4dcfbb556d1fc3cc66e7e185ab627ff53` | PASS |
| `ai/train.py` | `37df9d59c67f4a65b58e61d0b7ced776902075bf276d86e5f9e795200c457ba7` | PASS |
| E2 Reference Checkpoint | `849667c5928c1c40a6e1859fc3b4309e7c46b883ffc648ae1f8b60189ab041f2` | PASS |
| 실행 명령 | `b2f05e4df898e73e561c274557f3c1b5299a4693d1f1bf396547f0aa6d838e06` | PASS |

## 4. E2 exact 대 E3 boundary 비교

| 후보 | Train Acc | Validation Acc | median | p95 | `d=0/1/>=2` | 판정 |
|---|---:|---:|---:|---:|---:|---|
| E2 exact | 87.4525% | 89.5390% (`1010/1128`) | 0px | 8px | `1010/118/0` | FAIL |
| E3 boundary | 66.0214% | 77.5709% (`875/1128`) | 0px | 8px | `875/253/0` | **FAIL** |

- E3 best epoch: `109 / 200`
- E2 대비 Validation Accuracy 변화: `-11.9681 percentage points`
- E3에서 exact 90%에 필요한 정답 수: `1016`; 실측 `875`; 부족 `141`
- 오답 253개는 모두 `d_cell=1`이며 `d_cell>=2`는 0개다.
- neighbor weight 0.25는 이 데이터에서 exact argmax 성능을 개선하지 못했다.

## 5. FP32 Gate

| 항목 | 실측 | 기준 | 판정 |
|---|---:|---:|---|
| Validation exact Cell Accuracy | 77.5709% | >=90% | **FAIL** |
| Validation pixel error median | 0px | <=4px | PASS |
| Validation pixel error p95 | 8px | <=8px | PASS |
| Validation 표본 0개 Cell | 0 | 0 | PASS |
| Train/Validation Session 중복 | 0 | 0 | PASS |
| Color Gate TPR | 99.5833% | >=95% | PASS |
| Color Gate FPR | 0% | <=1% | PASS |

FP32 Gate 중 exact Cell Accuracy가 미달했다. 승인서 §5.1에 따라 최종 판정을
`FAIL-BOUNDARY-X1`로 고정하고 INT8/PTQ/QAT, 추가 실행, 외부 Test를 수행하지 않았다.

## 6. INT8/PTQ/QAT 실행 여부

| 단계 | 실행 | 근거 |
|---|---|---|
| PTQ INT8 | NO | FP32 Gate FAIL |
| RTL Integer Golden | NO | PTQ 미실행 |
| QAT | NO | FP32 Gate FAIL |
| 외부 Test 540 | NO | A 승인 범위 밖 |

E3 checkpoint는 실패 증빙용 Candidate이며 `model_v04 FINAL` 또는 배포 모델로 승격하지 않는다.

## 7. 제출 산출물

- `results/v06_boundary/postapproval_execution_record.json`
- `results/v06_boundary/e3_boundary_x1_history.json`
- `results/v06_boundary/e3_boundary_x1_split.json`
- `results/v06_boundary/e3_boundary_x1_fp32_metrics.json`
- `results/v06_boundary/e3_boundary_x1_per_frame.csv`
- `results/v06_boundary/e3_boundary_x1_error_histogram.json`
- `results/v06_boundary/e3_boundary_x1_checkpoint.pt` (실패 증빙 Candidate)
- `results/v06_boundary/manifest.sha256`
- `handoff/B_TO_A_V06_BOUNDARY_TRAINING_RESULT_001.md`

산출물 Manifest SHA-256:
`2b21d49ecc746f2cbc0aec78bf696891012c7af5d4f732561c28f7b742eb6980`

요청에 따라 위 제출 파일은 `b_to_a_v06_boundary_training_result_001.zip`으로도 묶어 전달한다.
ZIP에는 비공개 원본 Color Frame과 Dataset을 포함하지 않는다.
