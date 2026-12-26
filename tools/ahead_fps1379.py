# SPDX-License-Identifier: MIT
"""Hold the second SEAL to a fixed time, not a number of SPI transactions."""
from clock_fps1374 import Clock,REGS,make,cases,layout
from prepare_fps1379 import OUT,BASE
from pace_fps1374 import driver
from hashlib import sha256
import json,sys

class Held(Clock):
    def transfer(self,u,pc,size,user):
        op,kind=u.mem_read(u.reg_read(REGS[1]),2)
        start=self.now+2*(self.insns-self.prior)
        if op==224 and self.peer.pending and self.peer.pending[-1][1][0]==3:
            _,b=self.peer.pending[-1]
            if start>=self.until:self.peer.pending[-1]=(self.t+1,b)
        src=getattr(self,'source',None)
        if src and op==208 and self.cursor==2 and self.index==len(self.blocks) and start<self.offer:
            self.source=src[:2]
        try:super().transfer(u,pc,size,user)
        finally:
            if src:self.source=src
        if op==225 and kind==3:
            self.seals.append(self.now)
            self.until=self.now+(self.lag if len(self.seals)==2 else 100)*84
            if len(self.seals)==2:self.offer=self.now+self.ready_us*84
            _,b=self.peer.pending[-1]
            assert b[0]==3
            self.peer.pending[-1]=(self.t+1000000,b)
        self.bus1379.append((op,self.now,getattr(self,'cursor',0)))

def run(fw,mode,change,lag,ready):
    c=Held(fw,mode,layout(fw,mode))
    c.bus1379=[];c.seals=[];c.offer=10**12;c.ready_us=ready;c.lag=lag;c.change=change
    seq=make(*cases['late'])
    c.restart(seq)
    c.bus1379.clear()
    for g in (1,2,3):
        assert c.play_frame(g) and c.peer.active_gen==g and c.peer.sent==c.peer.retired
    def stamps(code):return [at for op,at,g in c.bus1379 if op==code]
    assert len(stamps(209))==len(stamps(210))==sum(map(len,seq))
    assert len(stamps(211))==len(stamps(234))==3
    ea=stamps(234)[1]
    d2=stamps(210)[-len(seq[2]):]
    # D3 follows the old display receipt and last payload POP, then a
    # final D1/D2 pair consumes the FPGA's independent commit receipt.
    assert max(ea,d2[-2])<stamps(211)[2]<d2[-1]
    assert stamps(209)[-len(seq[2])]>=c.offer
    assert all(a[1]<b[1] for a,b in zip(c.bus1379,c.bus1379[1:]))
    return dict(blocks=len(d2),ahead=sum(at<ea for at in d2),e0=sum(c.seals[1]<x<ea for x in stamps(224)),
        remaining_us=round((d2[-1]-ea)/84,2),ea_us=round((ea-c.seals[1])/84,2),
        last_pop_us=round((d2[-1]-c.seals[1])/84,2),d3_us=round((stamps(211)[2]-c.seals[1])/84,2),
        end_us=round((stamps(234)[2]-c.seals[1])/84,2),output=sha256(b''.join(c.trace)).hexdigest())
def main(root):
    results={}
    for mode in ('debug','release'):
        for name,fw in [('before',BASE),('after',root)]:
            change=round(driver(fw,mode,225,211)-31.3*84)
            for lag,ready in [(3000,0),(16000,0),(16000,10000),(21000,0),(21000,5000),(33000,0)]:
                row=results.setdefault(f'{mode}_{lag}_{ready}',{})
                row[name]=run(fw,mode,change,lag,ready)
                print(mode,name,lag,ready,row[name],flush=True)
                if name=='after':assert row[name]['output']==row['before']['output']
    (root/'ahead.json').write_text(json.dumps(results,indent=2))
if __name__=='__main__':main(OUT/sys.argv[1])
