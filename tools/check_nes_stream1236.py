# SPDX-License-Identifier: MIT
"""Sweep late replies separately from observed, unpadded SPI arrivals."""
import tempfile
from pathlib import Path

from arm_nes_stream1236 import CONTROL,ELF,Stream,r,v,scenario,old,chain


def replay(video,joined,timer,tick,mode):
    # Run every frame on one receiver. The partial prefix from the last
    # status is observed, but cannot authorize any read in the next frame.
    c=Stream(video,timer,tick)
    bench={g:(g,bus[0][0]-r.FIRST) for g,bus in joined.items()}
    arrivals=c.execute(joined,bench,mode)
    assert len(c.transactions)==sum(map(len,joined.values()))
    assert all((setup,post)==(942,2031) for _,setup,post,_ in c.transactions)
    assert min(map(min,c.slack.values()))>=0
    assert all(len(x)==18 for x in arrivals.values())
    return dict(frames=len(arrivals),arrival_count=sum(map(len,arrivals.values())),
                first_margin=min(x[1] for x in c.receipts),
                return_cost=max(x[0] for x in c.receipts),wakeups=len(c.waits),
                admissions=c.admission,point=scenario(mode)[1])


class Held(Stream):
    """One more partial response at the normal ready edge, with its real CRC."""
    def write(self,uc,kind,addr,size,value,user):
        if (addr==0x40020018 and value==1<<20 and
                len(self.transactions)-self.index>=8 and not self.passed):
            now=self.now()+(self.tick if self.point=="cs" else 0)
            t=(now*11904+46559)//46560
            if self.offer-1024<=t+303<self.offer:
                self.blank=self.partial[self.g]
                self.held.append(self.g)
        super().write(uc,kind,addr,size,value,user)


def sensitivity(video,ctrl,timer,tick,mode,states,bench,p):
    early=CONTROL.parent/"nes-window1233"/("chain03" if mode=="retry" else "chain04")
    with tempfile.TemporaryDirectory() as t:
        prior=r.together(early,p,chain.split(early,Path(t),p)[-1])[0]
    partial={g:bus[10][2:] for g,bus in prior.items()}
    for g,(tx,rx) in partial.items():
        assert tx[0]==208 and v.crc(rx[1:7],8)==rx[7] and not rx[2]&1
        assert 0<int.from_bytes(rx[5:7],"big")<251 and rx[3:5]==ctrl[g][10][3][3:5]
    delayed={g:[row[0:2]+[row[2]+1024]+row[3:] for row in seq] for g,seq in states.items()}
    out={}
    for point in ("none","early","entry","wake","cs"):
        c=Stream(video,timer,tick)
        before=c.execute(ctrl,bench,mode,states,point)
        d=Held(video,timer,tick)
        d.partial,d.held=partial,[]
        after=d.execute(ctrl,bench,mode,delayed,point)
        assert d.held==list(ctrl)
        cases=[]
        for g,x in before.items():
            y=after[g]
            assert x[4][0]==209 and y[4][0]==208 and y[5][0]==209
            assert [op for op,_ in x]==[op for op,_ in y[:4]+y[5:]]
            origin=bench[g][1]
            assert y[3][1]+303<delayed[g][1][2]-origin<y[4][1]+303
            extra=y[-1][1]-x[-1][1]
            assert extra>0
            end=origin+y[-1][1]+1288
            lead=until_ready=None
            if g<975:
                lead=bench[g+1][1]+r.FIRST-end
                # Only the second offer was perturbed. Use the original
                # next first offer as a reference, not a new RTL result.
                until_ready=states[g+1][0][2]-end
                assert 0<until_ready<lead
            cases.append(dict(frame=g,extra=extra,until_next_select=lead,
                              until_reference_first_offer=until_ready))
        out[point]=cases
    return out


class Cancel(r.Run):
    def foreground(self,uc,addr,size,user):
        if self.g==973 and v.word(self,v.TIM2+36)>22400:
            self.cut=len(self.transactions)
            v.write(self,self.ctx+20,(self.guard-8)|1)
        super().foreground(uc,addr,size,user)


def mid_stop(video,joined,timer,tick,mode,*,image=ELF,expected=11):
    delay,point=scenario(mode)
    c=Cancel(video,timer,tick)
    for g in (970,971,972):assert c.frame(g,joined[g],delay,point)
    completed=len(c.transactions)
    assert not c.frame(973,joined[973],delay,point)
    assert len(c.transactions)==c.cut and c.cut-completed==expected
    code=c.uc.mem_read(c.ctx+1406,1)[0]
    assert code and not c.step() and len(c.transactions)==c.cut
    c.cold()
    ref=r.FullReference(image)
    chain.pace.reset(ref)
    ref.trace=[]
    ref.save=True
    blocks=[bytes.fromhex(b) for g,i,b in (line.split() for line in old.D1.read_text().splitlines()) if g=='905']
    ref.measure(905,blocks)
    r.fallback(c,ref)
    return dict(code=code,previous=completed,cut=c.cut,blocks=len(blocks),map_bytes=4096)
