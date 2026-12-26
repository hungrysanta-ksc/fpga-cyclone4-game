# SPDX-License-Identifier: MIT
"""Model the linked RUN polling a controlled, externally delayed first block."""
from prepare_fps1374 import OUT,BASE,OLD
from verify_fps1373 import make,layout,cases,Replay
from measure_fps1370 import ClockPeer,schedule,REGS,ms
from decode_cart1155 import decode
import sys,json,statistics

class Clock(Replay):
    unmetered=False
    now=0
    change=0
    observe=False
    def call(self,name,args):
        self.prior=0
        r=super().call(name,args)
        self.now+=2*(self.insns-self.prior)
        return r
    def transfer(self,u,pc,size,user):
        if not hasattr(self,'source'):return super().transfer(u,pc,size,user)
        n=u.reg_read(REGS[3])
        op,kind=u.mem_read(u.reg_read(REGS[1]),2)
        self.now+=2*(self.insns-self.prior)
        self.prior=self.insns
        at=self.now
        cost=round(84*(31.3+n*8/5.25))+self.change
        self.now+=cost
        if hasattr(self,'packets'):
            if op==225:self.packets.append((len(self.packets)+1,self.now,kind))
            if op==211:self.prepared_at=self.now
        src=self.source
        if self.observe and not self.first:
            if op==208:
                self.starts1374.append(at)
                if at<self.ready:self.source=src[:self.cursor]
            if op==209 and not self.first:self.first=at
        if isinstance(self.peer,ClockPeer):
            self.peer.start=round(at*22/84)
            self.peer.now=round(self.now*22/84)
            self.peer.cost=self.peer.now-self.peer.start
            if op==225 and kind==7:self.tile=self.peer.now
        try:super().transfer(u,pc,size,user)
        finally:self.source=src

def wait(fw,mode,change):
    t=Clock(fw,mode,layout(fw,mode))
    t.change=change
    seq=make(['u844','u849'],[255,255])
    t.restart(seq[:1])
    assert t.play_frame(1) and t.cursor==1
    t.source=seq
    t.peer.generation=2
    t.peer.rearmed=False
    t.retired=True
    t.starts1374=[];t.first=0;t.observe=True;t.now=0;t.ready=50*84000
    for i in range(1600):
        assert t.call('nes_runtime165_step',[t.runtime])
        if t.first:break
    assert t.starts1374[-2]<t.ready<=t.starts1374[-1]<t.first,(i,t.ready,t.starts1374[-5:],t.first,t.calls[-8:])
    spans=[b-a for a,b in zip(t.starts1374,t.starts1374[1:])]
    return dict(d0=len(t.starts1374),steps=i+1,ready_ms=50,first_d1_ms=round(t.first/84000,5),
                avg_interval_us=round(statistics.mean(spans)/84,3),max_interval_us=round(max(spans)/84,3),
                residual_us=round((t.first-t.starts1374[-1])/84,3),
                mean_phase_wait_us=round((sum(j*j for j in spans)/2/sum(spans)+t.first-t.starts1374[-1])/84,3))

def late(fw,mode,change,slots):
    t=Clock(fw,mode,layout(fw,mode))
    t.change=change
    t.restart(make(*cases['late']))
    p=t.peer=ClockPeer(slots,0,0)
    for g in (1,2,3):
        p.first=None;p.stats.clear();t.now=0
        assert t.play_frame(g) and p.retired==p.sent
    return dict(rom=p.stats['rom'],ram=p.stats['ram'],rom_wait_ms=ms(p.stats['wait']),
                e8=p.stats['e8'],busy_ms=ms(p.stats['poll_busy']),first_e9_ms=ms(p.first),
                tile_ms=ms(t.tile),seal_ms=ms(p.seal))

def main(root):
    notes={}
    for mode in ('debug','release'):
        for name,path,change in [('before',BASE,0),('after',root,-60)]:
            row=notes[mode+'_'+name]=dict(poll=wait(path,mode,change))
            print(mode,name,row,flush=True)
            for phase in ('wide1','wide2'):
                row[phase]=late(path,mode,change,schedule(OLD/'fit01'/phase,'u3000')[1])
                print(phase,row[phase],flush=True)
    buf=(root/'synthetic.bin').read_bytes()
    peaks=decode(buf,board=160)['peaks']
    assert peaks and all(q['input_probe']['ready_response_to_d1_ms']>0 for q in peaks)
    (root/'clock.json').write_text(json.dumps(notes,indent=2))

def combined(root):
    from pace_fps1374 import paced
    import consumer_galaga1310 as consumer
    from unittest.mock import patch
    class Captured:
        # Feed the actual E1 sequence already emitted above. The generic
        # consumer would otherwise generate a second, differently timed plan.
        def __init__(self,*args):
            self.uc=t.uc
            self.symbols=t.symbols
            self.trace=t.trace
        def restart(self,stream):assert stream is seq
        def play_frame(self,i):
            return sum(tx[:2]==bytes([225,3]) for tx in self.trace)==3
    notes={}
    for scenario in ('late','entry'):
        seq=make(*cases[scenario])
        pair=notes[scenario]={}
        for label,fw,change in [('before',BASE,0),('after',root,-60)]:
            t=Clock(fw,'debug',layout(fw,'debug'))
            t.change=change
            t.restart(seq)
            p=t.peer=ClockPeer(schedule(OLD/'fit01/wide1',cases[scenario][0][-1])[1],0,0)
            t.packets=[]
            for i in (1,2,3):
                pos=len(t.packets)
                if i==3:t.now=0
                assert t.play_frame(i) and p.sent==p.retired
            start=t.packets[pos][1]
            plan=[(j,round((at-start)*21.47727/84),kind) for j,at,kind in t.packets[pos:]]
            assert plan[0][2]==1 and plan[-1][2]==3
            row=pair[label]=dict(first_begin_ms=round(start/84000,5),d3_ms=round(t.prepared_at/84000,5),delays={})
            print(scenario,label,row,flush=True)
            for delay in (0,4000,8000,12000):
                with patch.object(consumer,'Trial',Captured):
                    v=paced(fw,root/'combined2'/scenario/label/str(delay),seq,delay+round(start/84),plan)
                row['delays'][str(delay)]=v
                print(delay,v['ack_interval_ms'],v['last_dma_line'],flush=True)
    (root/'combined.json').write_text(json.dumps(notes,indent=2))
if __name__=='__main__':(combined if 'combined' in sys.argv else main)(OUT/sys.argv[1])
