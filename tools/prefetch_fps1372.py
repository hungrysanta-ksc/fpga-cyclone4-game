# SPDX-License-Identifier: MIT
"""Feed the actual ARM at three positions relative to SEAL. No time or FPS extrapolation."""
from verify_fps1371 import layout,source,SEQS
from prepare_fps1372 import OUT,BASE
from polls_fps1371 import Meter,REGS,Counter
from hashlib import sha256
import json,sys
class Gate(Meter):
    def transfer(self,u,addr,size,user):
        op,kind=u.mem_read(u.reg_read(REGS[1]),2)
        if op==225 and kind==3:self.seal_at=len(self.calls)
        if op==211:assert self.calls.count(234)==self.cursor-1
        if not hasattr(self,'source'):return super().transfer(u,addr,size,user)
        src=self.source
        if self.seal_at is None or len(self.calls)-self.seal_at<self.after:
            self.source=src[:self.peer.generation]
        try:
            super().transfer(u,addr,size,user)
        finally:self.source=src
        if op==208 and self.index==len(self.blocks):self.empty+=1

def prove(root,mode,after):
    t=Gate(root,mode,layout(root,mode))
    t.lag=100
    t.count=Counter()
    t.empty=0
    t.after=after
    t.seal_at=None
    t.restart(source(SEQS['late']))
    ahead=[]
    for i in range(1,5):
        before=t.ahead
        t.seal_at=None
        assert t.play_frame(i) and t.peer.active_gen==i and t.peer.sent==t.peer.retired
        ahead.append(t.ahead-before)
    assert t.calls.count(211)==t.calls.count(234)==4
    return dict(ahead=ahead,d1=t.calls.count(209),d2=t.calls.count(210),
        d0=t.calls.count(208),empty_d0=t.empty,e0=t.calls.count(224),output=sha256(b''.join(t.trace)).hexdigest())
if __name__=='__main__':
    root=OUT/sys.argv[1]
    control=prove(BASE,'debug',200)
    assert control['ahead']==[0]*4
    r=dict(before=control,scope='Fixed 100-transaction SEAL response. Vary when next source becomes readable. Four real ARM plans, synthetic availability.')
    for label,after in [('ready',0),('mid',60),('late',200)]:
        row=r[label]=prove(root,'debug',after)
        print(label,row,flush=True)
        assert row==prove(root,'release',after)
        assert all(row[k]==control[k] for k in ('output','d1','d2'))
    assert r['late']==control and r['ready']['empty_d0']<control['empty_d0']
    assert min(r['ready']['ahead'][:3])>=17 and min(r['mid']['ahead'][:3])>0
    (root/'prefetch.json').write_text(json.dumps(r,indent=2))
