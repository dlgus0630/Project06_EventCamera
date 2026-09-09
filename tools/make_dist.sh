#!/usr/bin/env bash
# dist/ 재생성 — 디스코드 업로드용 버전명 사본을 만든다.
# docs/ 와 handoff/ 가 정본이며, dist/ 는 항상 여기서 다시 만들어진다.
# 사용법:  ./tools/make_dist.sh
set -e
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

SPEC_V="v1.5"     # docs/TEAM_COMMON_AI_INTEGRATION_SPEC.md
PLAN_V="v1.4"     # docs/NPU_DEVELOPMENT_PLAN.md
ROLE_V="v1.6"     # docs/TEAM_ROLE_PLAN.md
IFC_V="v0.5"      # docs/interface_contract.md

rm -rf dist && mkdir -p dist

cp docs/TEAM_COMMON_AI_INTEGRATION_SPEC.md \
   "dist/NPU_EVENT_CAMERA_TEAM_COMMON_AI_INTEGRATION_SPEC_${SPEC_V}.md"
cp docs/NPU_DEVELOPMENT_PLAN.md \
   "dist/NPU_EVENT_CAMERA_NPU_TURRET_DEVELOPMENT_PLAN_${PLAN_V}.md"
cp docs/TEAM_ROLE_PLAN.md \
   "dist/NPU_EVENT_CAMERA_TURRET_TEAM_ROLE_PLAN_${ROLE_V}_PROGRESS.md"
cp docs/interface_contract.md   "dist/interface_contract_${IFC_V}.md"
cp docs/00_DOCUMENT_INDEX.md    dist/
cp docs/change_log.md           dist/
cp docs/integration_manifest.md dist/     # spec §27 버전표. 통합 전 대조용이라 공유한다
cp docs/MONITORING_APP_IMPLEMENTATION_GUIDE.md dist/
cp docs/LIVE_RUNTIME_GUIDE.md dist/
cp docs/freeze/*.md           dist/
cp handoff/*.md               dist/
# A/B/C 최종 승인·회신과 현재 변경요청만 포함한다.
cp docs/CHANGE_REQUEST_A_004_ps_pl_event_bridge.md dist/
cp A_TO_B_V06_E4_DEMO_FINAL_APPROVAL_001.md dist/
cp A_TO_C_V02_REQUEST_001.md  dist/
cp B_TO_A_FREEZE_APPROVAL_001.md dist/
cp docs/from_c/C_TO_A_APPROVAL_D3_A002_rev2.md dist/
cp docs/from_c/C_TO_A_REPLY_005.md dist/

cat > dist/_README_DO_NOT_EDIT.md <<'INNER'
# dist/ 는 자동 생성 폴더다

여기 있는 파일을 **직접 편집하지 마라.** `tools/make_dist.sh` 를 다시 돌리면 전부 덮어쓴다.

```text
정본  : docs/ , handoff/     <- 편집은 여기서
사본  : dist/                <- 디스코드 업로드용, 버전명만 붙인 복사본
```

갱신 절차:

```bash
# 1) docs/ 또는 handoff/ 에서 편집
# 2) 재생성
./tools/make_dist.sh
```

무엇을 누구에게 주는지는 `00_DOCUMENT_INDEX.md` 를 본다.
INNER

echo "dist/ 재생성 완료 — $(ls dist | wc -l) 개"
ls dist
