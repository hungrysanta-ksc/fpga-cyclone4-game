# SPDX-License-Identifier: MIT
"""Keep cart selection live, but consume only the final active SNES write sample."""
from build_nes_launch1266 import build,Path,sys
import shutil

WRITE=""" // /WR also enables the transceiver. Data need not be valid at its
 // leading edge. Keep address and data together on the final active
 // clock, then validate once on release. STOP clears write_q.
 reg [4:0] held_offset;
 reg [7:0] held_din;
 wire wr=write_n && write_q;
 wire abandon=read_n && !write_n && !write_q;"""

def stage(b):
    shutil.copytree(Path(__file__).resolve().parents[2]/"probes/nes-window1270/fit01/inputs",b)
    p=b/"nes_window1207.sv"
    s=p.read_text("ascii")
    def edit(before,after):
        nonlocal s
        assert s.count(before)==1,before
        s=s.replace(before,after)
    edit(" wire wr=read_n && !write_n && !write_q;",WRITE)
    edit("write_q<=!write_n;","""write_q<=!write_n;
   held_offset<=read_n && ctl ? address[4:0] : 5'd0;
   held_din<=din;""")
    edit("wr && display && publish && fence && din==1","wr && held_offset==2 && publish && fence && held_din==1")
    edit("if(wr && consume)","if(wr && held_offset==10)")
    edit("wr && display && !ack","wr && held_offset==2 && !ack")
    edit("wr && ctl && address[4:2]==4","wr && held_offset[4:2]==4")
    edit("wr && ctl && address[4:0]==11","abandon && ctl && address[4:0]==11")
    for key in ("echoed[address[1:0]]","case(address[1:0])","lane!=0 || din!=1","din!=gen[7:0]","din!=gen[15:8]","din!={7'd0,target}","3:if(|din)"):
        edit(key,key.replace("address","held_offset").replace("din","held_din"))
    p.write_bytes(s.encode("ascii"))

if __name__=="__main__":raise SystemExit(build(Path(sys.argv[1]),stage))
