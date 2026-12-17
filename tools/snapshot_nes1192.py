# SPDX-License-Identifier: MIT
"""Attach two host-owned capture snapshots to the existing row binding channel."""
from build_nes_verify1183 import ROOT, replace


def stage_snapshot(board):
    name="nes_snapshot1192.sv"
    # Match the text bytes bound to the archived Quartus fit.
    snapshot=(ROOT/"src/nes/rtl"/name).read_text(encoding="ascii")
    (board/name).write_bytes(snapshot.replace("\n","\r\n").encode("ascii"))
    with (board/"board.qsf").open("a") as f:
        print("set_global_assignment -name SYSTEMVERILOG_FILE "+name,file=f)
    replace(board/"nes_row_cart1187.sv", [
        ("output wire [15:0] request_gen","output wire request_owned,output wire [15:0] request_gen"),
        ("assign request_gen=owner;","assign request_gen=owner;assign request_owned=state!=RECEIVE || count!=0 || lane!=0 || sealed;")])
    path=board/"nes_sink_bridge165.sv"
    s=path.read_text()
    start=s.index(" wire close1187,bv,br,src_ready;")
    end=s.index(" nes_row_cart1187 delta",start)
    s=s[:start]+""" wire close1187,bv,bind_done,owned_snapshot,snap_valid,snap_bad,snap_fatal;
 wire [39:0] message;wire [15:0] requested,snap_gen;wire [5:0] snap_groups;
 reg was_done;
 always @(posedge raw_clk)was_done<=cap_done1187;
 nes_snapshot1192 snapshots(.clk(clk),.raw_clk(raw_clk),.reset(session_reset||stop||fault),
   .capture(cap_done1187&&!was_done),.eligible(cap_ok1187),.capture_gen(cap_gen1187),.capture_groups(cap_groups1187),
   .binding(binding1187),.ending(ending1187),.unsupported(unsupported1187),
   .binding_gen(binding_gen),.slot(binding_slot),.tag(binding_tag),.bind_valid(bv),.bind_take(bind_done),.bind_word(message),
   .owner_known(owned_snapshot),.owner(requested),.final_ack(tr_retired&&tr_op==3),.ack_gen(tr_gen),
   .valid(snap_valid),.rejected(snap_bad),.fatal(snap_fatal),.generation(snap_gen),.groups(snap_groups));
"""+s[end:]
    a=s.index(".request_gen(requested),.fatal_binding(")
    b=s.index(".plan_gen(message",a)
    s=s[:a]+""".request_owned(owned_snapshot),.request_gen(requested),.fatal_binding(snap_fatal),
   .snapshot_rejected(snap_bad),.snapshot_valid(snap_valid),.snapshot_gen(snap_gen),.groups(snap_groups),
   .plan_valid(bv),"""+s[b:]
    path.write_bytes(s.encode())
