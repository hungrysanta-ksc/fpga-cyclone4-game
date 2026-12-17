# Reuse the dual-clock mailbox protocol. Each forward payload stays
# unchanged until the receiver's capture and round-trip acknowledge.
set c1246 {nes_live_joint:core|nes_cold1246:retire_cold}
set p1246 "$c1246|nes_native_mailbox165:receipt"
foreach q {sr[0] sr[1]} {
 set_false_path -to [cdc576_pin "$p1246|$q"]
}
foreach {src dst} {request req_sync[0] acknowledge ack_sync[0] dr[1] up_src[0] sr[1] up_dst[0]} {
 set a [cdc181_exact "$p1246|$src"]
 set z [cdc181_exact "$p1246|$dst"]
 set_max_delay 11.904 -from $a -to $z
 set_false_path -hold -from $a -to $z
}
for {set n 0} {$n<16} {incr n} {
 set a [cdc181_exact [format {%s|held[%d]} $p1246 $n]]
 set z [cdc181_exact [format {%s|received[%d]} $p1246 $n]]
 set_max_delay 11.904 -from $a -to $z
 set_false_path -hold -from $a -to $z
}
set z [cdc181_exact [format {%s|abandoned[0]} $c1246]]
set a [get_registers {*|nes_sink_spi165:endpoint|restart*}]
if {![get_collection_size $a]} {error "missing restart source"}
set_max_delay 11.904 -from $a -to $z
set_false_path -hold -from $a -to $z
