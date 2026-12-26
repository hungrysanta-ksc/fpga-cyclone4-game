# SPDX-License-Identifier: MIT
"""Challenge the D2-to-D0 foreground interval on each final Thumb link."""
from replay_fps1403 import Timed,flow,prev,scene,OUT,json,sys
from run_nes_input_arm1192 import crc

def run(fw, mode, fault):
    seq,slots,ds=scene(1862)
    class Inject(Timed):
        held=False
        changed=False
        def count(self,u,addr,size,user):
            if self.held and fault=='stall':
                return flow.Track.count(self,u,addr,size,user)
            super().count(u,addr,size,user)
        def transfer(self,u,pc,size,user):
            addr=u.reg_read(flow.REGS[2])
            super().transfer(u,pc,size,user)
            if self.held:
                assert self.spi_op==208
                self.held=False
                data=bytearray(u.mem_read(addr,8))
                if fault=='crc':data[-1]^=1
                if fault=='token':
                    data[4]^=1
                    data[-1]=crc(data[1:7],8)
                u.mem_write(addr,bytes(data))
                self.changed=True
                self.span=self.spi_start-self.start_hold
            if getattr(self,'cursor',0)==3 and self.spi_op==210 and self.index==3:
                assert not self.changed and self.now>self.seals[1]+self.lag*84
                self.held=True
                self.start_hold=self.now
    q=Inject(fw,mode,flow.layout(fw,mode))
    q.change=round(flow.overhead(fw,mode)-31.3*84)
    q.bus1379=[];q.sizes=[];q.seals=[]
    q.offer=10**12;q.lag=16000;q.ready_us=27500;q.delays=ds
    q.restart(seq)
    q.peer=prev.Probe(slots,0,0)
    for g in (1,2):assert q.play_frame(g)
    q.peer.generation=3
    q.peer.rearmed=False
    q.retired=True
    for _ in range(1600):
        ok=q.call('nes_runtime165_step',[q.runtime])
        if not ok or q.peer.rearmed:break
    assert q.changed and not q.held
    n=sum(op==211 for op,*_ in q.edges)
    if fault in ('crc','token'):
        assert not ok and not q.peer.rearmed and n==2 and len(q.seals)==2
        assert q.index==3 and q.edges[-1][0]==208
    else:
        assert ok and q.peer.rearmed and n==3 and len(q.seals)==3
        assert q.peer.sent==q.peer.retired
    return dict(d3=n,next_status_us=round(q.span/84,3))

if __name__=='__main__':
    fw=OUT/sys.argv[1]
    rows={m:{k:run(fw,m,k) for k in ('clean','stall','token','crc')} for m in ('debug','release')}
    print(rows)
    (fw/'d2_tests.json').write_text(json.dumps(rows,indent=2))
