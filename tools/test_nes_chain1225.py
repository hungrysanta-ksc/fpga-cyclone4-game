# SPDX-License-Identifier: MIT
"""Continuous CPU, DMC, PPU, history, queue and cartridge traffic."""
from pathlib import Path
import sys
import test_nes_split1224 as split
from test_nes_split1224 import game,TB
from report_nes_split1224 import old

def inputs(wd,b,cpu_root=None):
    # Bus strobes are relative to this capture, so odd-frame shortening
    # cannot detach the next generation from its own PPU start edge.
    split.inputs(wd,b)
    for phase in (6,24):
        cpu=(cpu_root or out_base/"cpu00")/f"s1-p{phase}-c1"
        polls=cpu/"polls.txt"
        bursts=old.bursts(cpu)
        with (wd/f"bus{phase}.txt").open("w") as f:
            for event,poll in zip(old.rows(cpu/"events"),old.rows(polls),strict=True):
                g,_,seal,*_,show,ack,line,_=event
                assert g==poll[0] and line<=246
                if g<970:continue
                assert poll[5]<poll[1]<=poll[6]
                offset=305881-seal
                print(g,poll[5],305881+poll[6],bursts[g][0][0]+offset,show+offset,ack+offset,len(bursts[g]),file=f)
                for t,n in bursts[g]:print(t+offset,n,file=f)

def bench(board):
    s=split.bench(board)
    chain=(TB/"chain1225.svh").read_text()
    bus,tasks=chain.split(" integer fd,")
    assert " bit cart_rd=1,cart_wr=1;" in bus
    s=s[:s.index("   while(begin_frame!==")]+"""   run_chain();
 end
 initial begin repeat(180) #1000000000;$fatal(1,"timeout");end
endmodule
"""
    # 968/969 histories include only the 29 rows populated since 905.
    # report_nes_chain1225 checks this bound independently.
    for a,b in [
      (" nes_probe console("," nes_probe console(.joypad_clock(joypad_clock),.joypad_out(joypad_out),"),
      ("rows.extent=32","rows.extent=29"),("rows.older=32","rows.older=29"),
      ("bit live,ack,permit;","bit live,permit; wire ack;"),
      (".cart_addr(24'd0),.cart_in(8'd0),.cart_rd(1'b1),.cart_wr(1'b1)",
       ".cart_addr(cart_addr),.cart_in(cart_in),.cart_rd(cart_rd),.cart_wr(cart_wr),.cart_out(cart_out),.cart_hit(cart_hit),.tile_ack(ack)"),
      (" wire [31:0] ref_word;",bus+" wire [31:0] ref_word;"),
      (" integer i,start_read,len;", " integer i,start_read,len;\n"+" integer fd,"+tasks)]:
        assert s.count(a)==1,a
        s=s.replace(a,b)
    if "--unclocked" in sys.argv:
        s=s.replace(".joypad_clock(joypad_clock),.joypad_out(joypad_out),","")
    if "--extended" in sys.argv:
        s=s.replace("rows.extent=29","rows.extent=32").replace("rows.older=29","rows.older=32")
    return s

if __name__=="__main__":
    if len(sys.argv)<5 or set(sys.argv[5:])-{"--extended","--unclocked"}:
        sys.exit("OUT QUESTA BOARD GAME [--extended] [--unclocked]")
    out_base=Path(sys.argv[1]).parent
    split.align=True
    game.bootstrap=split.shifted
    game.SV=game.SV+["nes_native_mailbox165.sv","nes_native_export203.sv","nes_native_queue1191.sv","nes_sram1211.sv"]
    game.physical=inputs
    game.bench=bench
    game.run(*map(Path,sys.argv[1:5]))
