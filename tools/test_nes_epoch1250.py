# SPDX-License-Identifier: MIT
"""Two cold pairs on a running T65/PPU, with SRAM contention and a second STOP."""
from pathlib import Path
import sys,shutil
import test_nes_split1224 as split
from test_nes_split1224 import game,TB
from test_nes_resident1245 import once
from arm_nes_epoch1250 import P,W

def inputs(wd,board):
    split.inputs(wd,board)
    shutil.copy(W/"arm03/proof.hex",wd)
    f=wd/"sram1211_input.svh"
    f.write_text(once(f.read_text(),".src_clk(clk),.host_ready",".src_clk(clk),.reset(reset||stop),.host_ready"))

def bench(board):
    s=split.bench(board)
    s=s[:s.index('   $readmemh("slots.hex"')]+s[s.index("   playing=1;"):]
    s=s[:s.index("   while(begin_frame!==")]+"""   $readmemh("proof.hex",pages);
   epoch50();
 end
 initial begin repeat(150) #1000000000;$fatal(1,"timeout");end
endmodule
"""
    s=s.replace("frame.cart","capture50.frame.cart")
    s=once(s," nes_probe console("," nes_probe console(.joypad_clock(joypad_clock),.joypad_out(joypad_out),")
    s=once(s," nes_native_frame201 frame(.clk(clk),.reset(boot),.release_request(release_request),","""
 nes_native_capture201 capture50(.clk(clk),.reset(boot),.release_frame(release_request),
   .cold_commit(commit50),.cold_owner(owner50),.rebuilding(rebuild),.seeded(seeded),.joined(joined),
   .proof_valid(proof50),.proof_take(take50),.proof_bad(invalid),.proof_byte(proof_value),.proof_offset(pos50[11:0]),
   .reader_drained(1'b1),.retire_commit(commit50),.retire_generation(owner50),
   .export_error(export_error),.source_ready(1'b1),.source_is_rom(1'b1),.source_writing(1'b0),
   .live_epoch(32'd37),.lease_fault(lease_error),.waiting_display(waiting50),.retire_permitted(allowed50),
   .export_permitted(export_ok),.lease_valid(prior_valid),.pending_export(pending50),""")
    s=once(s,".release_frame(release_source)",".effective_release(release_source)")
    s=once(s,".cart_addr(24'd0),.cart_in(8'd0),.cart_rd(1'b1)",".cart_addr(loc),.cart_in(8'd0),.cart_rd(!reading)")
    s=once(s,".reset(boot),.warm_map(warm_map)",".reset(boot||stop),.warm_map(warm_map && !rebuild)")
    s=once(s,".start_permitted(1'b1)",".start_permitted(export_ok || (prior_valid && !pending50))")
    # Use the core ROM port but keep the direct CHR requester idle in cold mode.
    s=once(s,".tile_abort(stop)",".tile_abort(stop||rebuild)")
    sv=(TB/"epoch1250.svh").read_text()
    defs,tasks=sv.split("always @(posedge clk)begin",1)
    s=once(s,' `include "sram1211_input.svh"',defs+'\n `include "sram1211_input.svh"')
    return once(s," integer i,start_read,len;"," integer i,start_read,len;\n always @(posedge clk)begin"+tasks)

if __name__=="__main__":
    out=Path(sys.argv[1])
    split.align=True
    game.bootstrap=split.shifted
    game.SV=game.SV+["nes_native_mailbox165.sv","nes_native_export203.sv","nes_native_queue1191.sv",
                    "nes_sram1211.sv","nes_native_capture201.sv","nes_capture_lease201.sv"]
    game.bench=bench
    game.physical=inputs
    if not (W/"state02").exists():shutil.copytree(P/"nes-window1248/state02",W/"state02")
    game.run(*map(Path,sys.argv[1:5]))
