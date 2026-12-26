# SPDX-License-Identifier: MIT
"""Count actual ARM entries and bind the observed E9 and ACK inputs."""
from prepare_fps1407 import OUT,PREVIOUS,LAST05
from replay_fps1405 import flow,prev,scene,timing_phase
from return_fps1405 import digest
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_SP, UC_ARM_REG_LR
from unittest.mock import patch
from collections import Counter
from pathlib import Path
import json,sys

class Observed(prev.Timestamp):
    def __init__(self,fw,mode,l):
        super().__init__(fw,mode,l)
        self.layout=l
        self.visits=[]
        self.nowgen=0
        self.search=Counter()
        def entry(u,addr,size,user):
            if user=='begin':
                self.nowgen=u.reg_read(flow.REGS[3]) & 65535
                self.visits.append(dict(g=self.nowgen,dirty=u.reg_read(flow.REGS[2])-1,
                                        resident=u.reg_read(flow.REGS[0]),bg=0,obj=0,zero=0,find=0,exact=0))
            elif self.visits:
                r=self.visits[-1]
                sp=u.reg_read(UC_ARM_REG_SP)
                if user=='slot':
                    q=int.from_bytes(u.mem_read(sp,4),'little')
                    kind=u.mem_read(q+l['nes_plan191']['kind'],1)[0]
                    r[('bg','obj','zero')[kind]]+=1
                elif user=='find':
                    flags=int.from_bytes(u.mem_read(sp+4,4),'little')&255
                    assert flags<2
                    r['find']+=1
                    r['exact']+=flags
        for name,event in [('nes_resident211_begin','begin'),('nes_resident211_slot','slot'),('find221','find')]:
            addr=self.symbols[name]&~1
            self.uc.hook_add(UC_HOOK_CODE,entry,event,begin=addr,end=addr)
    def play_frame(self,g):
        result=super().play_frame(g)
        r=self.visits[-1]
        assert r['g']==g
        for k in ('writes','hits'):
            r[k]=int.from_bytes(self.uc.mem_read(r['resident']+self.layout['nes_resident211'][k],4),'little')
        del r['resident']
        return result

def observe(name,key,mode):
    fw={'previous':PREVIOUS,'clean':LAST05/'clean'}.get(name,OUT/name)
    end,offer=map(int,key.split('/'))
    seq,slots,ds=scene(end)
    with patch.object(flow,'Track',Observed),patch.object(flow,'ClockPeer',prev.Probe):
        row,_,t=flow.run(fw,mode,seq,*timing_phase(offer),slots,ds)
    assert len(t.visits)==3
    folder=OUT/'timing'/name/(key.replace('/','-')+'-'+mode)
    if (folder/'row.json').exists():
        assert json.loads((folder/'row.json').read_bytes())['output']==row['output']
    r=t.visits[-1]
    r['keys']=digest(t.trace)
    commit=max(b for op,a,b,n in t.edges if op==211)
    first=next(b for op,a,b,n in t.edges if op==233 and b>=commit)
    r['to_e9_us']=round((first-commit)/84,3)
    r['to_wire_us']=round((t.seals[-1]-commit)/84,3)
    return r

if __name__=='__main__':
    for name in sys.argv[1].split(','):
        data={}
        for key in sys.argv[2:]:
            v=data[key]=observe(name,key,'debug')
            print(name,key,{k:v[k] for k in v if k!='keys'},flush=True)
        (OUT/name/'slots.json').write_text(json.dumps(data,indent=2))
