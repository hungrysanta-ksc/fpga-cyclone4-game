# SPDX-License-Identifier: MIT
"""Issue previous committed scroll in the first gap after prefix D2."""
from pathlib import Path
import sys,tempfile
import replay_nes_chain1225 as replay
import replay_nes_service1218 as service
from report_nes_rows1227 import ROOT as PRIOR,base,split,P

ROOT=P/"nes-window1228"
OFFSET=3500


def windows():
    folder=PRIOR/"chain01"
    with tempfile.TemporaryDirectory() as tmp:
        pins=split(folder,Path(tmp),6)[-1]
    return {g:raw[next(i for i,x in enumerate(raw) if x[2][0]==210)+2][1] for g,raw in pins.items()}


def times():
    schedule=initial()
    # Latch the queue only after the final SPI edge. Anchor on the
    # start of frame 970. The SNES clock then runs continuously.
    events=service.rows(PRIOR/"cpu01/s1-p6-c1/events")
    origin=events[-6][2]-events[0][2]-305881-base.measurements(PRIOR/"chain01",6)[970][1]
    for g,t in windows().items():
        schedule[g]=origin+t+OFFSET
    return schedule


def inject(mode):
    def queue(wd,lead):
        service.Queue.queue(wd,lead)
        path=wd/"queue.lua"
        original=path.read_text()
        if mode=="stop":
            # STOP arrives between the last independent read and $601c.
            text=original.replace("assert(value and not sent)",
                "if g==970 and reads==74 and a==0x6001 then value=1 end\n assert(value and not sent)")
        elif mode=="copy":
            text=original.replace("return record(1,a,packet:byte(a-0x400000+1))",
                "local v=packet:byte(a-0x400000+1)\n if g==970 and reads==74 then v=v~1 end\n return record(1,a,v)")
        elif mode=="identity":
            text=original.replace("packet=f:read(37)",
                "packet=f:read(37)\n  if g==970 then packet=packet:sub(1,8)..string.char(0)..packet:sub(10) end")
        else:
            raise ValueError(mode)
        assert original!=text
        path.write_text(text)
    replay.receiver.Local.queue=staticmethod(queue)


def exercise(mesen,out,folder=None):
    out.mkdir()
    bench,local=replay.receiver.cpu.BENCH,replay.receiver.Local
    for mode in ("stop","copy","identity"):
        replay.receiver.cpu.BENCH,replay.receiver.Local=bench,local
        inject(mode)
        try:
            replay.replay(folder or PRIOR/"chain01",mesen,out/mode)
        except ValueError as e:
            if not str(e).endswith("CPU rejected 970"):
                raise
        else:
            raise AssertionError(mode)
        path=out/mode/"s1-p6-c1"
        events=service.rows(path/"events")
        assert [x[0] for x in events]==list(range(907,970))
        assert not any(x.startswith("970 ") for x in (path/"dma-events").read_text().splitlines())
        print("rejected",mode,"before DMA and publication")


initial=service.times
if __name__=="__main__":
    if "--overlap" in sys.argv:
        replay.receiver.Local.overlap=True
    replay.receiver.Local.gap_pair="--pair" in sys.argv
    service.times=times
    if "--faults" in sys.argv:
        exercise(Path(sys.argv[2]),Path(sys.argv[1]))
    else:
        replay.replay(PRIOR/"chain01",Path(sys.argv[2]),Path(sys.argv[1]))
