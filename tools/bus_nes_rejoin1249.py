# SPDX-License-Identifier: MIT
"""Cancel after both proofs and the CPU grant, then replay with no system reset."""
import sys,math,tempfile
from pathlib import Path
from bus_nes_handoff1248 import bench,test,once

P=Path("../probes")
Y=P/"nes-window1248"
T=P/"nes-window1247"
# Replay the slower Mesen migration with the bridge bench's SPI clock.
def span(phase):
    times={k:int(t) for k,g,t in map(str.split,(T/f"abort02/{phase}-normal/switch.log").read_text().splitlines()) if g=="909"}
    return times["resume"]-times["grant"]

POLLS=math.ceil(max(map(span,(6,24)))*23280/5952/5148)
def join(board,wd,count):
    tb=bench(board,wd,98)
    s=tb.read_text()
    start=s.index("  command();if(rx[2]!==16)")
    fence=s[start:s.index("  submit_frame();maps.feed(1);",start)]
    s=once(s,"  for(count=1;count<=98;count++)begin","""  for(integer pass=0;pass<2;pass++)begin
  for(count=1;count<=(pass?98:97);count++)begin""")
    s=once(s,"if(count==1)begin","if(count==1 && pass==0)begin")
    s=once(s,'if(joined)$fatal(1,"grant without entry");',f"""if(joined)$fatal(1,"grant without entry");
       repeat(pass?{POLLS}:3)begin
         command();
         if(rx[2]!==2 || rx[6]!==97 || joined || !permit)$fatal(1,"early join");
       end
       if(!pass)begin
         put('h606b,1);repeat(16)@(negedge sys);
         if(!hold || permit || joined || maps.dut.check_map.usable || maps.armed)$fatal(1,"cancel");
         command();if(rx[2]!==16)$fatal(1,"STOP");
         frame_gen=0;released=0;retired=0;
{fence}
         romsel=0;fetch('ha000,rom['h2000]);romsel=1;
         if(joined || permit)$fatal(1,"stale permission");
         submit_frame();maps.feed(1);
       end else begin""")
    s=once(s,'$fatal(1,"missing E0");','$fatal(1,"missing E0");\n       end')
    s=once(s,"  $fclose(stream);",f"""  end
  $display("REJOIN1249 grants=2 proofs=16384 polls={POLLS} packets=195");
  $fclose(stream);""")
    tb.write_text(s)
    h=wd/"histories.sv"
    h.write_text(once(h.read_text(),"ticks>3000000","ticks>8000000"))
    return tb

def run(out,q):
    with tempfile.TemporaryDirectory() as t:
        src=Path(t)
        for f in ("expected.txt","arrivals.tsv","wire.txt"):
            data=(Y/"test08"/f).read_text().splitlines(True)
            if f=="wire.txt":
                assert len(data)==202 and data[-4]==data[-3]
                data=data[:-3]+[data[-3]]*4+data[:-3]+[data[-3]]*POLLS+data[-3:]
            else:data=data[:97]+data
            (src/f).write_text("".join(data))
        test(out,q,Y/"fit02/inputs",src,T/"gate06",build=join,packets=195,extra=15+POLLS)
        for f in ("expected.txt","arrivals.tsv","wire.txt"):(out/f).write_bytes((src/f).read_bytes())
        print("polls",POLLS)

if __name__=="__main__":run(*map(Path,sys.argv[1:]))
