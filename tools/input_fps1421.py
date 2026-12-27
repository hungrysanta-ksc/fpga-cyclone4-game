# SPDX-License-Identifier: MIT
"""Leave the next D0 unanswered until a chosen checked poll. Count actual D1/D2 loans."""
import json
from concurrent.futures import ProcessPoolExecutor
from replay_fps1421 import ARM,BASE,OUT,scenes,stream
from run_nes_input_arm1192 import crc,REGS

class Offered(stream.Trial):
    def transfer(self,uc,pc,size,data):
        self.op=uc.mem_read(uc.reg_read(REGS[1]),1)[0]
        self.length=uc.reg_read(REGS[3])
        if self.op==225 and uc.mem_read(uc.reg_read(REGS[1])+1,1)[0]==3:
            self.sealed=True
        super().transfer(uc,pc,size,data)
        if self.op==209 and self.cursor>self.peer.generation:
            self.read+=1
            self.wire+=self.length
        if self.op==210 and self.cursor>self.peer.generation:
            self.returned+=1
            if not self.sealed:self.early+=1

    def status(self):
        rx=super().status()
        if self.op==208 and self.cursor>self.peer.generation and self.index==0 and self.left:
            self.left-=1
            body=rx[1:2]+bytes(1)+rx[3:5]+bytes(2)
            return b'\0'+body+bytes([crc(body,8)])
        return rx

    def play_frame(self,g):
        self.sealed=False
        self.left=self.skip
        self.read=self.returned=self.wire=self.early=0
        ok=super().play_frame(g)
        assert ok and self.read==self.returned and self.early<=7
        self.result.append((self.early,self.returned,self.wire))
        return ok

def check(job):
    scene,skip,delay=job
    seq=scenes(scene)
    results={}
    for path in (BASE,OUT/'ordinary',ARM):
        m=Offered(path,'debug',stream.layout(path,'debug'))
        m.skip=skip
        m.result=[]
        m.restart(seq)
        m.uc.mem_write(m.symbols['nes_board_id'],b'\xa4')
        m.peer.delay=delay
        for g in range(1,len(seq)+1):
            assert m.play_frame(g) and m.peer.sent==m.peer.retired
        assert m.calls.count(211)==len(seq)==m.calls.count(234)
        assert m.calls.count(209)==m.calls.count(210)==sum(map(len,seq))
        # The payload and order on screen cannot depend on a borrowed input.
        trace=[x for x in m.trace if x[0]==225]
        if path==ARM:assert trace==ordinary
        if path.name=='ordinary':ordinary=trace
        results[path.name]=m.result[2:-1]
    label=f'{scene}-{skip}-{delay}'
    print(label,results,flush=True)
    return label,results

if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool:
        a=dict(pool.map(check,[(s,n,d) for s in ('ten','entry','mid','mid2') for n,d in ((0,2),(1,2),(3,8),(200,8))]))
    (OUT/'loans.json').write_text(json.dumps(a,indent=2))
