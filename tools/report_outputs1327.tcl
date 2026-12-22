# Inspect register-to-pin connectivity only. This separate timing session
# does not change the production SDC or the full STA result.
package require ::quartus::sta
project_open board
create_timing_netlist
read_sdc
create_clock -name output_probe -period 381
set pins [get_ports *]
set_output_delay -clock output_probe -max 0 $pins
set_output_delay -clock output_probe -min 0 $pins
update_timing_netlist
set f [open [lindex $quartus(args) 0] w]
foreach check {setup hold} {
 foreach_in_collection path [get_timing_paths -$check -from [all_registers] -to $pins -npaths 20000 -nworst 5000] {
  set a [get_node_info -name [get_path_info -from $path]]
  set b [get_node_info -name [get_path_info -to $path]]
  puts $f [join [list $check $a $b] "\t"]
 }
}
close $f
delete_timing_netlist
project_close
