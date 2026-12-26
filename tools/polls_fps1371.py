# SPDX-License-Identifier: MIT
"""SPI cost per actual linked RUN. Queue latency in transaction units, not a physical clock."""
from verify_fps1371 import Replay,layout,source,SEQS,BASE,OUT,Counter,json,sys
from wire_galaga1304 import REGS

class Meter(Replay):
    def transfer(self,uc,addr,size,userdata):
        _,ptr,_,n=[uc.reg_read(reg) for reg in REGS]
        op,kind=uc.mem_read(ptr,2)
        self.peer.delay=self.lag if op==225 and kind==3 else 2
        self.count[f'{op:02X}']+=n
        super().transfer(uc,addr,size,userdata)

def check(root,mode,lag):
    m=Meter(root,mode,layout(root,mode))
    m.count=Counter()
    m.lag=lag
    m.restart(source(SEQS['late']+['u2970']))
    ahead=[]
    for i in range(1,5):
        prev=m.ahead
        assert m.play_frame(i) and m.peer.active_gen==i and m.peer.sent==m.peer.retired
        ahead.append(m.ahead-prev)
    assert set(m.count)<=set('D0 D1 D2 D3 E0 E1 E8 E9 EA'.split())
    return dict(bytes=m.count,wire_only_ms=round(sum(m.count.values())*8/(2625 if root==BASE else 5250),4),
        ahead=ahead,calls=Counter(f'{op:02X}' for op in m.calls),loan=m.count_lend)

def main(root):
    data=dict(scope='4 late samples with fifth input ready. SEAL consumes 2 or 100 transactions. No wall-clock credit or CPU timing.')
    for lag in (2,100):
        rows=data[str(lag)]={}
        for name,path in (('1370',BASE),('cache_spi',OUT/'arm01'),('startup4',OUT/'arm02'),('1371',root)):
            r=rows[name]=check(path,'debug',lag)
            print(lag,name,r,flush=True)
            if name in ('1370','1371'):assert check(path,'release',lag)==r
    (root/'polls.json').write_text(json.dumps(data,indent=2)+'\n')
if __name__=='__main__':main(OUT/sys.argv[1])
