# PPT 용 RTL Schematic 프로젝트 생성 (GUI 로 열어서 캡처하는 용도)
#   합성/구현을 하지 않는다. Elaborated Design 만 보면 되므로 프로젝트만 만든다.
# 사용법: cd build && vivado -mode batch -source ../sim/make_schem_proj.tcl
#   그 뒤  vivado build/schem_proj/schem_proj.xpr   로 GUI 열기
set PART xc7z020clg400-1
set HERE [file normalize [file dirname [info script]]]
set ROOT [file normalize [file join $HERE ..]]
set RTL  [file join $ROOT rtl npu]

create_project -force schem_proj ./schem_proj -part $PART
add_files [glob $RTL/*.v]
add_files $RTL/npu_defs.vh

# npu_defs.vh 는 Verilog Header + global include 여야 한다 (개발 지침의 회귀 주의사항)
set_property file_type   {Verilog Header} [get_files npu_defs.vh]
set_property is_global_include true       [get_files npu_defs.vh]

set_property top npu_core [current_fileset]
update_compile_order -fileset sources_1

puts "=========================================="
puts " 프로젝트 생성 완료: build/schem_proj/schem_proj.xpr"
puts " GUI:  vivado build/schem_proj/schem_proj.xpr"
puts " 그 뒤 Flow Navigator > RTL ANALYSIS > Open Elaborated Design > Schematic"
puts "=========================================="
