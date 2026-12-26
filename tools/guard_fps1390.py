# SPDX-License-Identifier: MIT
"""Exercise counted-lane reuse against stale geometry and independently expand output."""
from replay_fps1389 import *
from prepare_fps1390 import OUT as NEW
from verify_fps1390 import capture,ref
from unicorn import UC_HOOK_CODE
from check_nes_hybrid1275 import REGS

class Poison(ref.Replay):
    def __init__(self,fw,mode,l):
        super().__init__(fw,mode,l)
        self.marks=[]
        def overwrite(u,pc,size,user):
            ctx,_,data,n=(u.reg_read(i) for i in REGS)
            if n<12 or bytes(u.mem_read(data,2))!=bytes([224,0]):return
            end=l['nes_native165']['usage']
            u.mem_write(ctx,bytes([0xa5^len(self.marks)])*end)
            self.marks.append(ctx)
        at=self.symbols['nes_native165_packet']&~1
        self.uc.hook_add(UC_HOOK_CODE,overwrite,begin=at,end=at)
    def play_frame(self,i):
        ok=super().play_frame(i)
        assert i<=len(self.marks)<=min(i+1,3),(i,self.marks)
        return ok

def main(trial):
    report={}
    import capture_fps1390
    import replay_fps1389 as prev
    for nums in (*cases,(2313,2315,2319),(1642,1644,1646)):
        key=nums[-1]
        if key==1646:
            with patch.object(prev,'OUT',NEW),patch.object(prev,'NOW',NEW),patch.object(prev,'capture_fps1389',capture_fps1390):
                seq,slots,d,dirty,part,pattern=source(NEW/'bus',nums)
                assert dirty==[[9],[9]]
        else:seq,slots,d,dirty,part,pattern=source(NOW/'bus' if key==2319 else RTL,nums)
        seq=narrow(seq,dirty)
        out=report[key]={}
        for name,fw,mode in [('baseline',BASE,'debug'),('debug',trial,'debug'),('release',trial,'release')]:
            with patch.object(ref,'Replay',Poison if name!='baseline' else ref.Replay):
                out[name]=capture(fw,mode,seq)
            assert [r['digest'] for r in out[name]]==[r['digest'] for r in out['baseline']]
        assert out['debug']==out['release']
        print(key,out['baseline'][-1]['wire'],out['debug'][-1]['wire'],flush=True)
    (trial/'poison.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':main(NEW/sys.argv[1])
