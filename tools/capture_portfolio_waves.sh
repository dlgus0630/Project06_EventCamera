#!/usr/bin/env bash
# xsim 파형창을 그대로 png 로 캡처한다. GUI 를 Xvfb(가상 화면)에 띄우고 xwd 로 뜬다.
# 이 PC 에는 ImageMagick / netpbm / PIL 이 없어서 변환은 tools/xwd2png.py 가 한다.
#
#   ./tools/capture_portfolio_waves.sh
#
# 결과: results/portfolio_waveforms/*.png
# 먼저 ./sim/run_wave.sh 로 wsim_* 스냅샷이 만들어져 있어야 한다.
#
# 두 단계다.
#   1) xsim -tclbatch : 원하는 구간만 log_wave 하고, 어떤 신호를 보여줄지
#                       wave config(.wcfg) 까지 만들어 둔다.
#                       .wcfg 가 없으면 GUI 는 열려도 파형칸이 텅 빈다.
#   2) xsim --gui <wdb> -view <wcfg> : 파형 뷰어로 열고 화면을 찍는다
# start_gui 는 Vivado 셸만 띄우고 파형창을 안 여니 쓰지 않는다.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DISP="${NPU_WAVE_DISPLAY:-:98}"
SCREEN="2400x1400x24"
WAIT_S="${WAIT_S:-25}"         # GUI 가 다 그려질 때까지 기다리는 시간(초)

if [ -z "${XILINX_VIVADO:-}" ]; then
  for _s in /tools/Xilinx/Vivado/2024.2/settings64.sh \
            "$HOME"/xilinx/Vivado/2024.2/settings64.sh \
            "$HOME"/Xilinx/Vivado/2024.2/settings64.sh; do
    [ -f "$_s" ] && { source "$_s"; break; }
  done
fi
command -v xsim >/dev/null || { echo "ERROR: Vivado 를 못 찾았다" >&2; exit 1; }
command -v Xvfb >/dev/null || { echo "ERROR: Xvfb 가 없다" >&2; exit 1; }
command -v xwd  >/dev/null || { echo "ERROR: xwd 가 없다" >&2; exit 1; }
PYTHON_BIN=python3
[ -x "$ROOT/.venv/bin/python" ] && PYTHON_BIN="$ROOT/.venv/bin/python"

cd "$ROOT/build" || { echo "ERROR: build/ 가 없다. ./sim/run_wave.sh 를 먼저 돌려라" >&2; exit 1; }
mkdir -p "$ROOT/results"
OUT="$ROOT/results/portfolio_waveforms"
mkdir -p "$OUT"

# pkill -f 는 패턴이 자기 명령줄에도 들어 있어서 자폭한다. -x(이름 정확히)만 쓴다.
pkill -x xsim 2>/dev/null || true

if ! xdpyinfo -display "$DISP" >/dev/null 2>&1; then
  Xvfb "$DISP" -screen 0 "$SCREEN" -nolisten tcp > xvfb.log 2>&1 &
  echo "Xvfb $DISP 시작 (pid $!)"
  for _ in $(seq 1 20); do
    xdpyinfo -display "$DISP" >/dev/null 2>&1 && break
    sleep 0.5
  done
fi
xdpyinfo -display "$DISP" >/dev/null 2>&1 || { echo "ERROR: Xvfb 가 안 떴다" >&2; exit 1; }

one() {
  local name="$1" snap="$2" body="$3"
  echo ""; echo "=== $name ==="
  [ -d "xsim.dir/$snap" ] || { echo "  스냅샷 $snap 이 없다. ./sim/run_wave.sh 먼저"; return 1; }

  # --- 1 단계: wdb + wcfg ---
  printf '%s\nsave_wave_config wave_cap_%s.wcfg\nexit\n' "$body" "$name" > "cap_$name.tcl"
  rm -f "wave_cap_$name.wdb" "wave_cap_$name.wcfg"
  xsim "$snap" -tclbatch "cap_$name.tcl" -wdb "wave_cap_$name.wdb" \
       -log "cap_gen_$name.log" > /dev/null 2>&1
  [ -f "wave_cap_$name.wdb" ]  || { echo "  wdb 생성 실패 -> cap_gen_$name.log"; return 1; }
  [ -f "wave_cap_$name.wcfg" ] || { echo "  wcfg 생성 실패 -> cap_gen_$name.log"; return 1; }
  echo "  wdb $(du -h "wave_cap_$name.wdb" | cut -f1) / wcfg $(du -h "wave_cap_$name.wcfg" | cut -f1)"

  # --- 2 단계: GUI 로 열고 캡처 ---
  # 픽셀로 '다 그려졌는지' 판정하려 했더니 스플래시·시작화면·검은화면에 차례로 속았다.
  # 로딩이 15~20 초면 끝나므로 그냥 넉넉히 기다리고 한 번 찍는다.
  DISPLAY="$DISP" xsim --gui "wave_cap_$name.wdb" -view "wave_cap_$name.wcfg" \
       > "cap_gui_$name.log" 2>&1 &
  local pid=$! left="$WAIT_S"
  while [ "$left" -gt 0 ]; do
    sleep 10; left=$((left - 10))
    kill -0 "$pid" 2>/dev/null || { echo "  xsim 이 먼저 종료됨"; tail -3 "cap_gui_$name.log"; break; }
  done

  if DISPLAY="$DISP" xwd -root -out "cap_$name.xwd" 2>/dev/null; then
    "$PYTHON_BIN" "$ROOT/tools/xwd2png.py" "cap_$name.xwd" "$OUT/${name}_full.png" --cropwin
    "$PYTHON_BIN" "$ROOT/tools/xwd2png.py" "cap_$name.xwd" "$OUT/${name}_portfolio.png" \
        --crop 600,95,890,625
  else
    echo "  ** xwd 실패 **"
  fi
  kill "$pid" 2>/dev/null || true
  wait "$pid" 2>/dev/null || true
}

# cycle_cnt N 의 절대시각 ~= 82,015 ns + N*10 ns  (START 가 8,201.5 cycle 째)
#   Conv1 끝 35,843 cy -> 440,445 ns  /  DONE 125,845 cy -> 1,340,465 ns
targets=("$@")
[ ${#targets[@]} -eq 0 ] && targets=(axi full topc)

for t in "${targets[@]}"; do
  case "$t" in
    axi) one axi wsim_tb_npu_axi 'log_wave -recursive *
run 800 ns
create_wave_config axi
add_wave /tb_npu_axi/clk
add_wave /tb_npu_axi/aresetn
add_wave /tb_npu_axi/awaddr
add_wave /tb_npu_axi/awvalid
add_wave /tb_npu_axi/awready
add_wave /tb_npu_axi/wdata
add_wave /tb_npu_axi/wvalid
add_wave /tb_npu_axi/wready
add_wave /tb_npu_axi/bvalid
add_wave /tb_npu_axi/araddr
add_wave /tb_npu_axi/arvalid
add_wave /tb_npu_axi/arready
add_wave /tb_npu_axi/rdata
add_wave /tb_npu_axi/rvalid' ;;

    pe) one pe wsim_tb_npu_pe 'log_wave -recursive *
run 1500 ns
create_wave_config pe
add_wave /tb_npu_pe/*' ;;

    requant) one requant wsim_tb_npu_requant 'log_wave -recursive *
run 1500 ns
create_wave_config requant
add_wave /tb_npu_requant/*' ;;

    # 구간만 log_wave 하면 뷰는 0~전체시간으로 열려서 트레이스가 폭 0.06% 로 안 보인다.
    # GUI 든 배치든 줌 Tcl 명령이 없고 wcfg 의 <zoom_setting> 스키마도 공개돼 있지 않다.
    # 대신 clk 을 빼면 전 구간을 기록해도 깨끗하다 — layer 는 4 번, buf_sel 도 4 번만 바뀐다.
    full) one full wsim_tb_npu_full 'log_wave /tb_npu_full/busy
log_wave /tb_npu_full/done
log_wave /tb_npu_full/cycle_cnt
log_wave /tb_npu_full/dut/u_ctrl/state
log_wave /tb_npu_full/dut/u_ctrl/layer
log_wave /tb_npu_full/dut/u_ctrl/conv_done
log_wave /tb_npu_full/dut/u_dp/buf_sel
log_wave /tb_npu_full/target_valid
log_wave /tb_npu_full/target_x
log_wave /tb_npu_full/target_y
log_wave /tb_npu_full/target_score
run all
create_wave_config full
add_wave /tb_npu_full/busy
add_wave /tb_npu_full/dut/u_ctrl/state
add_wave /tb_npu_full/dut/u_ctrl/layer
add_wave /tb_npu_full/dut/u_ctrl/conv_done
add_wave /tb_npu_full/dut/u_dp/buf_sel
add_wave /tb_npu_full/cycle_cnt
add_wave /tb_npu_full/done
add_wave /tb_npu_full/target_valid
add_wave /tb_npu_full/target_x
add_wave /tb_npu_full/target_y
add_wave /tb_npu_full/target_score' ;;

    topc) one topc wsim_tb_top_system_c 'log_wave /tb_top_system_c/src_valid
log_wave /tb_top_system_c/src_window_end
log_wave /tb_top_system_c/tensor_start
log_wave /tb_top_system_c/dut/evt_we
log_wave /tb_top_system_c/dut/npu_busy
log_wave /tb_top_system_c/dut/npu_done
log_wave /tb_top_system_c/dut/npu_target_valid
log_wave /tb_top_system_c/dut/npu_target_x
log_wave /tb_top_system_c/dut/npu_target_y
log_wave /tb_top_system_c/dut/npu_target_score
log_wave /tb_top_system_c/irq
log_wave /tb_top_system_c/status_led
log_wave /tb_top_system_c/servo_pos_stat
log_wave /tb_top_system_c/control_stat
log_wave /tb_top_system_c/laser_en
run all
create_wave_config topc
add_wave /tb_top_system_c/src_valid
add_wave /tb_top_system_c/src_window_end
add_wave /tb_top_system_c/tensor_start
add_wave /tb_top_system_c/dut/evt_we
add_wave /tb_top_system_c/dut/npu_busy
add_wave /tb_top_system_c/dut/npu_done
add_wave /tb_top_system_c/dut/npu_target_valid
add_wave /tb_top_system_c/dut/npu_target_x
add_wave /tb_top_system_c/dut/npu_target_y
add_wave /tb_top_system_c/dut/npu_target_score
add_wave /tb_top_system_c/irq
add_wave /tb_top_system_c/status_led
add_wave /tb_top_system_c/servo_pos_stat
add_wave /tb_top_system_c/control_stat
add_wave /tb_top_system_c/laser_en' ;;

    *) echo "모르는 이름: $t" ;;
  esac
done

echo ""; echo "=== 결과 ==="
ls -l "$OUT"/*.png 2>/dev/null || echo "png 가 없다"
