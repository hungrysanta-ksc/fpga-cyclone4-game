# SPDX-License-Identifier: MIT
"""Hold the receipt for a known number of bus operations; vary availability independently."""
from verify_fps1373 import *
from polls_fps1371 import Meter,REGS

class Trigger(Meter):
    def transfer(self,u,addr,size,user):
        op,kind=u.mem_read(u.reg_read(REGS[1]),2)
        if op==225 and kind==3:self.seal_at=len(self.calls)
        if op==211:assert self.calls.count(234)==self.cursor-1
        if not hasattr(self,'source'):return super().transfer(u,addr,size,user)
        src=self.source
        if self.after>=0 and (self.seal_at is None or len(self.calls)-self.seal_at<self.after):
            self.source=src[:self.peer.generation]
        if op==209 and not self.index:self.first.setdefault(self.cursor,len(self.calls))
        try:super().transfer(u,addr,size,user)
        finally:self.source=src

def sequence(root,mode,lag,after):
    keys=['u844','u849','u854','u858']
    t=Trigger(root,mode,layout(root,mode))
    t.lag=lag
    t.count=Counter()
    t.after=after
    t.seal_at=None
    t.first={}
    t.restart(make(keys,[255,255,0,0]))
    ahead=[];seals=[];ea=[]
    for i in range(1,5):
        before=t.ahead
        t.seal_at=None
        assert t.play_frame(i) and t.peer.active_gen==i and t.peer.sent==t.peer.retired
        ahead.append(t.ahead-before)
        seals.append(t.seal_at)
        ea.append(len(t.calls)-1)
    assert t.calls.count(211)==t.calls.count(234)==4
    assert t.calls.count(209)==t.calls.count(210)==sum(map(len,t.source))
    return dict(ahead=ahead,d1=t.calls.count(209),d2=t.calls.count(210),
        d0=t.calls.count(208),e0=t.calls.count(224),bytes=sum(t.count.values()),
        first_minus_seal=[t.first[i+2]-seals[i] for i in range(3)],
        first_minus_ea=[t.first[i+2]-ea[i] for i in range(3)],
        output=sha(b''.join(t.trace)))

if __name__=='__main__':
    root=OUT/sys.argv[1]
    report={}
    for lag,after in [(2,-1),(100,-1),(100,60),(100,200),(250,0)]:
        pair=report[f'{lag}_{after}']={}
        for name,path in [('before',BASE),('after',root)]:
            v=pair[name]=sequence(path,'debug',lag,after)
            print(lag,after,name,v['first_minus_seal'],v['ahead'],v['bytes'],flush=True)
            assert v==sequence(path,'release',lag,after)
        assert pair['before']['d1']==pair['after']['d1']
    for name in ('before','after'):
        assert len(set(x[name]['output'] for x in report.values()))==1
    (root/'loan.json').write_text(json.dumps(report,indent=2))
