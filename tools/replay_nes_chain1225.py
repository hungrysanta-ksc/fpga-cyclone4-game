# SPDX-License-Identifier: MIT
"""Charge each observed external history write, last scan and missed tile poll."""
from pathlib import Path
import sys
import replay_nes_ppu1221 as receiver
from report_nes_chain1225 import W, FRAMES, groups, old, measurements


def bind(cap,lead,folder):
    trace=groups(folder,lead)
    for g in FRAMES:
        events=trace[g]
        writes=[(int(t),int(a)) for k,t,a in (x for x in events if x[0]=="H")]
        records=cap[g]["W"]
        for (t,a),record in zip(writes,records,strict=True):
            assert a==record[1]
            record[0]=t
        end,=[int(x[1]) for x in events if x[0]=="T"]
        cap[g]["E"][0][-1]=end
        assert end>max(t for t,_ in writes)
    return cap


def replay(folder,mesen,out,share=False):
    # Optional initial pass while the second clock phase is running.
    # Audit still checks both native traces independently.
    def source(phase):
        return 6 if share else phase

    class Game(receiver.Local):
        def schedule(self,wd,changes):
            bind(self.log,source(self.lead),folder)
            return super().schedule(wd,changes)

    measured=out.parent/(out.name+"-times")
    measured.mkdir()
    for phase in (6,24):
        src=old.rows(W.parent/f"nes-window1224/measured/source1-{phase}.txt")
        for g,row in measurements(folder,source(phase)).items():
            assert src[g-905][0]==g and src[g-905][2]==row[8]
            src[g-905][5]=row[3]
        (measured/f"source1-{phase}.txt").write_text("".join(" ".join(map(str,x))+"\n" for x in src))
    receiver.Local=Game
    receiver.replay(out,mesen,measured,True)


if __name__=="__main__":
    if sys.argv[1]=="estimate":
        # 970 and 971 measured in chain03 up to the first 971 DMA.
        dest=W/"estimate"
        dest.mkdir()
        for phase in (6,24):
            rows=old.rows(W.parent/f"nes-window1224/measured/source1-{phase}.txt")
            for row in rows:
                if row[0] in (970,971):
                    row[5]=317993
            (dest/f"source1-{phase}.txt").write_text("".join(" ".join(map(str,x))+"\n" for x in rows))
        receiver.replay(W/"cpu00",Path(sys.argv[2]),dest,True)
    else:
        replay(*map(Path,sys.argv[1:4]),share="--shared" in sys.argv)
