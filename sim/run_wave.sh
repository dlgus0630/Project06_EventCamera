#!/usr/bin/env bash
# 파형(.wdb) 생성 전용.  run_sim.sh 는 -debug off 라 파형이 안 남는다.
# 회귀 판정은 run_sim.sh 가 계속 담당한다. 이 스크립트는 발표/디버깅용 파형만 만든다.
#   ./sim/run_wave.sh                    기본 4 종
#   ./sim/run_wave.sh tb_npu_pe          개별 지정
#   TV_DIR=../test_vectors/case01/ ./sim/run_wave.sh
# 결과: build/wave_<tb>.wdb
#   보기: xsim --gui build/wave_<tb>.wdb
set +u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [ -z "$XILINX_VIVADO" ]; then
  for _s in "$VIVADO_SETTINGS" \
            /media/user7/data/tools/Vivado/2024.2/settings64.sh \
            /tools/Xilinx/Vivado/2024.2/settings64.sh \
            "$HOME"/Xilinx/Vivado/2024.2/settings64.sh \
            "$HOME"/xilinx/Vivado/2024.2/settings64.sh \
            /opt/Xilinx/Vivado/2024.2/settings64.sh; do
    [ -n "$_s" ] && [ -f "$_s" ] && { source "$_s"; break; }
  done
fi
if ! command -v xvlog >/dev/null 2>&1; then
  echo "ERROR: Vivado 를 못 찾았다. VIVADO_SETTINGS 로 settings64.sh 를 지정해라." >&2
  exit 1
fi

RTL="$ROOT/rtl/npu"; RTLI="$ROOT/rtl/integration"
RTLE="$ROOT/rtl/event"; RTLC="$ROOT/rtl/control"
TB="$ROOT/tb/npu";  TBI="$ROOT/tb/integration"
TBE="$ROOT/tb/event"; TBC="$ROOT/tb/control"
mkdir -p "$ROOT/build"; cd "$ROOT/build"

TBS=("$@")
[ ${#TBS[@]} -eq 0 ] && TBS=(tb_npu_pe tb_npu_requant tb_npu_full tb_npu_axi)

TV_DIR="${TV_DIR:-../test_vectors/}"
W_DIR="${W_DIR:-../weights/}"
echo "=== xvlog ===  TV_DIR=$TV_DIR  W_DIR=$W_DIR"
xvlog --incr -i "$RTL" \
  -d NPU_TV_DIR="\"$TV_DIR\"" -d NPU_WEIGHT_DIR="\"$W_DIR\"" \
  "$RTL"/npu_requant.v "$RTL"/npu_pe.v "$RTL"/npu_act_buf.v \
  "$RTL"/npu_weight_rom.v "$RTL"/npu_conv_dense.v "$RTL"/argmax_decoder.v \
  "$RTL"/npu_datapath.v "$RTL"/npu_controller.v "$RTL"/npu_core.v \
  "$RTLI"/npu_axi.v "$RTLI"/top_system.v \
  "$RTLE"/event_adapter.v "$RTLE"/event_accumulator.v \
  "$RTLC"/servo_pwm.v "$RTLC"/tracking_controller.v \
  "$RTLC"/laser_head_controller.v "$RTLC"/laser_interlock.v \
  "$RTLC"/dual_head_control.v "$RTLC"/c_event_control_top.v \
  "$RTLI"/top_system_c.v \
  "$TB"/tb_npu_requant.v "$TB"/tb_npu_pe.v \
  "$TB"/tb_npu_conv_dense.v "$TB"/tb_npu_full.v \
  "$TBI"/tb_npu_axi.v "$TBI"/tb_top_system.v \
  "$TBE"/tb_event_adapter.v "$TBE"/tb_event_accumulator.v \
  "$TBE"/tb_event_pipeline.v \
  "$TBC"/tb_servo_pwm.v "$TBC"/tb_servo_pwm_sweep.v \
  "$TBC"/tb_tracking_controller.v "$TBC"/tb_laser_head_controller.v \
  "$TBC"/tb_laser_interlock.v "$TBC"/tb_dual_head_control.v \
  "$TBC"/tb_c_event_control_top.v \
  "$TBI"/tb_top_system_c.v \
  || exit 1

FAIL=0
for t in "${TBS[@]}"; do
  echo ""; echo "=== $t (wave) ==="

  # 신호 선별. tb_npu_full 은 125,845 cycle 을 돌아서 전체를 덤프하면 WDB 가 커지고
  # 파형창도 못 읽는다. 발표에 쓸 신호만 남긴다.
  {
    echo 'proc lw {pat} {'
    echo '  set o [get_objects $pat]'
    echo '  if {[llength $o]} { log_wave $o } else { puts "### skip: $pat" }'
    echo '}'
    case "$t" in
      tb_npu_full)
        for s in clk rstn start busy done cycle_cnt \
                 target_valid target_x target_y target_score; do
          echo "lw /$t/$s"
        done
        echo "lw /$t/dut/u_ctrl/*"
        for s in buf_sel conv_busy am_busy; do echo "lw /$t/dut/u_dp/$s"; done
        ;;
      *) echo 'log_wave -recursive *' ;;
    esac
    echo 'run all'
    echo 'exit'
  } > "wave_$t.tcl"

  xelab -debug typical --incr -s "wsim_$t" "$t" > "xelab_wave_$t.log" 2>&1 || {
      echo "xelab 실패: build/xelab_wave_$t.log"; tail -20 "xelab_wave_$t.log"; FAIL=1; continue; }
  xsim "wsim_$t" -tclbatch "wave_$t.tcl" -wdb "wave_$t.wdb" \
       -log "xsim_wave_$t.log" | grep -vE "^$|^###"
  grep -q "\[FAIL\]" "xsim_wave_$t.log" && { echo "  ** $t 에 [FAIL] 이 있다 **"; FAIL=1; }
  if [ -f "wave_$t.wdb" ]; then
    echo "  -> build/wave_$t.wdb  ($(du -h "wave_$t.wdb" | cut -f1))"
  else
    echo "  ** WDB 가 안 나왔다 **"; FAIL=1
  fi
done

echo ""
[ $FAIL -eq 0 ] && echo "########## WAVE OK ##########" || echo "########## 문제 있음 ##########"
echo "보기: xsim --gui build/wave_<tb>.wdb"
exit $FAIL
