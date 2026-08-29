# V06 Same-Day Preflight Report

- 기준 문서: `A_TO_B_V06_SAME_DAY_FINAL_DECISION_001.md`
- Profile ID: `DEMO_BLUE_01`
- Split 전략: Session 단위 고정 (`seed=42`)
- 외부 Test 540: 사용하지 않음

| 항목 | 실측 값 |
|---|---|
| Train Frame / Session | 3,492 / 3 (`target=2,893`, `no-target=599`) |
| Validation Frame / Session | 1,727 / 2 (`target=1,128`, `no-target=599`) |
| Train/Validation Session 중복 | `0` |
| Frame SHA 중복 | `0` (5,219개 Current Frame SHA 전부 고유) |
| 외부 Test 540 사용 | `0` |
| 원본 Previous/Current Color 보존 | `YES` (각 NPZ의 원본 Frame 참조 및 Current Frame SHA 포함) |
| Current Label 정의 | 파란 Marker의 Current Frame 중심을 8x8 Cell의 exact one-hot으로 변환 |
| Positive/Negative 생성식 | `ai/dataset.py::frame_to_gray64`, `build_event_tensor`; BGR→GRAY, `INTER_AREA` 64x64, `d=current-previous`, Positive=`d>8 ? clip(d,0,127) : 0`, Negative=`d<-8 ? clip(-d,0,127) : 0`, HWC `int8` 64x64x2 |
| HSV Color Gate 설정 | `ai/v06_raw_private/<session>/session.json::color_gate_candidate`, `ai/color_masked_event.py`; H=88..118, S>=120, V>=100, area=250..12000, morphology 3x3 open 1회/close 1회 |

## 동결 확인

- Dataset Manifest: `results/v06_same_day/dataset_manifest.json`
- Frozen Split: `results/v06_same_day/frozen_split.json`
- Mask 설정은 결과 확인 전에 `configs/color_masked_event_v01.json`으로 동결했다.
- E1/E2 후보 선택·학습·평가에 외부 Test Frame을 사용하지 않는다.
- E2 Mask 생성에는 Ground Truth Cell/중심을 사용하지 않는다.

