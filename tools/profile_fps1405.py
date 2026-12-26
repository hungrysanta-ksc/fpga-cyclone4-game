# SPDX-License-Identifier: MIT
"""Attribute the work between COMMIT and the last E9 to linked ARM basic blocks."""
from replay_fps1405 import *
from collections import Counter
from bisect import bisect
class Profile(Timed):
    def __init__(self,*a):
        self.cpu=Counter()
        super().__init__(*a)
    def count(self,u,addr,size,user):
        before=self.insns
        super().count(u,addr,size,user)
        if len(getattr(self,'seals',()))==2:self.cpu[addr]+=self.insns-before
    def transfer(self,u,pc,size,user):
        super().transfer(u,pc,size,user)
        if len(getattr(self,'seals',()))==2:
            if self.edges[-1][0]==211:self.cpu.clear()
            if self.edges[-1][0]==233:self.saved=self.cpu.copy()
def sample(root,end):
    seq,slots,d=scene(end)
    with patch.object(flow,'Track',Profile):
        _,_,t=flow.run(root,'debug',seq,*timing_phase(8000),slots,d)
    sym={a&~1:k for k,a in t.symbols.items() if a&1}
    addrs=sorted(sym)
    costs=Counter()
    for a,n in t.saved.items():costs[sym[addrs[bisect(addrs,a)-1]]]+=n
    print(end,sum(costs.values()),costs.most_common(12))
    return dict(costs=costs,hot=t.saved.most_common(30))
if __name__=='__main__':
    root=OUT/sys.argv[1]
    (root/'profile.json').write_text(json.dumps({k:sample(root,k) for k in [2012,2014,849,851]},indent=2))
