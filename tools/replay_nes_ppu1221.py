# SPDX-License-Identifier: MIT
"""Expose the exact interval of ready times having identical 65816 observations."""
from argparse import Namespace
from pathlib import Path
import shutil
import sys
import tempfile
import replay_nes_residency1205 as cpu
import replay_nes_local1220 as prior
from replay_nes_local1220 import P, RTL, Local, run, traces


def replay(out,mesen,measured=None,zero=False):
    # Use the measured 1220 synthetic control for the polling oracle. A new
    # trace is equivalent only if every negative and positive poll still agrees.
    args=Namespace(out=out,mesen=mesen,rows=P/"nes-window1220/cap01",
                   capture=P/"nes-window1219/timed01",rtl=RTL,
                   fast_blank=True,echo_registers=True,strides=[1],leads=[6,24],
                   modes=[1],continuous=True,delay_ms=0,defer=False)
    stream=Local(args)
    stream.zero_address=zero
    stream.mode=0
    stream.test="rom04"
    if measured:
        prior.W=measured.parent
        stream.mode=1
        stream.test=measured.name
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        tb=cpu.BENCH.parent
        for name in ("residency1205.lua","dma_timeline1191.lua"):
            shutil.copy(tb/name,wd)
        if getattr(stream,"overlap",False):
            path=wd/"residency1205.lua"
            text=path.read_text().replace(" if queue then queue.check() end","")
            check="bind(cb.write,0x6062,0x6062,function()"
            assert text.count(check)==1
            path.write_text(text.replace(check,check+"\n if queue then queue.check() end"))
        lua=(tb/"map_side1183.lua").read_text()
        lua=lua.replace("local ready,start","local prev_poll,accept_poll;local ready,start")
        lua=lua.replace("g=gen;first_visible=nil","g=gen;first_visible=nil;prev_poll=-1;accept_poll=nil")
        lua=lua.replace("return emu.getState().masterClock-start>=ready and 1 or 0",
            """local t=emu.getState().masterClock-start
               if t<ready then assert(not accept_poll);prev_poll=t;return 0 end
               accept_poll=accept_poll or t;return 1""")
        lua=lua.replace('table.concat(sizes," ")','table.concat(sizes," ")," ",prev_poll," ",assert(accept_poll)')
        (wd/"map_side1183.lua").write_text(lua)
        cpu.BENCH=wd/cpu.BENCH.name
        run(args,stream)
    for lead in args.leads:
        folder=out/f"s1-p{lead}-c1"
        side=folder/"sides.txt"
        side.rename(folder/"polls.txt")
        with side.open("w") as f:
            for line in (folder/"polls.txt").read_text().splitlines():
                print(*line.split()[:5],file=f)
    traces(args.out,stream.log)


if __name__=="__main__":
    replay(*map(Path,(s for s in sys.argv[1:] if s!="--zero")),zero="--zero" in sys.argv[1:])
