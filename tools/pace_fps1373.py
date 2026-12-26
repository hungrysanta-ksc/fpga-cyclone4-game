# SPDX-License-Identifier: MIT
"""Model the earliest bus delivery of generation three. Real 65816 and ARM packet order."""
from verify_fps1373 import *
from loan_fps1373 import Trigger,REGS
from unittest.mock import patch

class Wire(Trigger):
    def transfer(self,u,addr,size,user):
        op,kind=u.mem_read(u.reg_read(REGS[1]),2)
        # 1372 8-byte D0 = 43.5 us, 20-byte E0 = 62.5 us at 5.25 MHz.
        self.us+=31.3+8*u.reg_read(REGS[3])/5.25
        if op==225:self.e1.append((len(self.e1)+1,self.us,kind))
        super().transfer(u,addr,size,user)

def schedule(fw,stream):
    t=Wire(fw,'debug',layout(fw,'debug'))
    t.e1=[];t.us=0;t.lag=2;t.after=-1;t.count=Counter();t.first={}
    t.restart(stream)
    for i in (1,2,3):
        if i==3:pos=len(t.e1)
        assert t.play_frame(i) and t.peer.active_gen==i
    packet=t.e1[pos:]
    assert packet[0][2]==1 and packet[-1][2]==3
    return [(i,round((at-packet[0][1])*21.47727),kind) for i,at,kind in packet]

def paced(fw,folder,seq,delay,plan):
    times=','.join(f'[{i}]={at}' for i,at,kind in plan)
    needs=[];tile=0
    for i,at,kind in plan:
        # Four outstanding packet credits, at most one tile header pending.
        gate=max(i-4,tile if kind==7 else 0)
        if gate>=plan[0][0]:needs.append(f'[{i}]={gate}')
        if kind==7:tile=i
    base=cpu.instrument
    def instrument(script):
        s=base(script)
        assert s.count('if not packet then')==1 and s.count('event("retire",index')==1
        s='local emit={'+times+'};local needs={'+','.join(needs)+'};local returned={}\n'+s
        s=s.replace('event("retire",index','returned[index]=emu.getState().masterClock;event("retire",index')
        return s.replace('if not packet then',"""if not packet and generation==2 then
      local j=index+1
      local due=ready+assert(emit[j])
      local prior=needs[j]
      if prior then due=math.max(due,assert(returned[prior])+roundtrip) end
      if emu.getState().masterClock<due then return 0 end
    end
    if not packet then""".replace('roundtrip','1342'))
    with patch.object(cpu,'instrument',instrument),patch.object(cpu,'source',lambda unused:seq):
        v=cpu.measure(fw,folder,[1,2,3],delay)
    lines=[s.split() for s in (folder/'events').read_text().splitlines()]
    assert [int(p[4]) for p in lines if p[0]=='head' and p[-1]=='3']==[x[2] for x in plan]
    v['ppu_before_seal']=sum(int(p[4]) for p in lines[:next(i for i,p in enumerate(lines) if p[0]=='head' and p[4]=='3' and p[-1]=='3')] if p[0]=='dma' and p[3]!='128')
    v['bus_span_ms']=round(plan[-1][1]/21477.27,4)
    return v

def main(root):
    report={}
    for label,(keys,masks) in cases.items():
        for name,fw in [('before',BASE),('after',root)]:
            dirty=masks if name=='after' else [255 if m else 0 for m in masks]
            seq=make(keys,dirty)
            plan=schedule(fw,seq)
            for dt in [0,4000,8000,12000]:
                case=label+str(dt)
                v=report.setdefault(case,{})[name]=paced(fw,root/'paced'/case/name,seq,dt,plan)
                print(case,name,v['ppu_before_seal'],v['seal_to_ack_ms'],v['ack_interval_ms'],flush=True)
        (root/'paced.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':main(OUT/sys.argv[1])
