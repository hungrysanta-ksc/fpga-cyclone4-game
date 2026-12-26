# SPDX-License-Identifier: MIT
"""Run actual NROM ARM RUN against a deterministic, delayed SPI peer.
One service unit is a transaction, not a time estimate. No FPS inference."""
from wire_nes_hybrid1275 import Wire,Peer,REGS,Machine,palette,crc
from check_nes_hybrid1275 import R,W,words
from arm_galaga1304 import pictures,link,root,baseline
from plan_cart1106 import blocks
import sys,json

class Delayed(Peer):
    def __init__(self):
        super().__init__(2)
        self.token=1
        self.ready_at=0
        self.empty=0
        self.groups=0
        self.obj=0
        self.stalls=0
    def exchange(self,tx,t):
        self.advance(t)
        if tx[0]==0xe8 and self.jobs and t<self.ready_at:
            r=bytearray(20)
            r[1:3]=b'\xd7\x04'
            r[4:6]=self.accepted.to_bytes(2,'big')
            r[19]=crc(r[1:19],8)
            self.empty+=1
            return bytes(r)
        data=super().exchange(tx,t)
        if tx[0]==0xe9:
            group=[]
            for kind,off,size,tok in self.jobs:
                self.obj+=kind
                if group and group[-1][0]==kind and sum(group[-1][1:3])==off and group[-1][2]+size<=2048:
                    k,a,n,token=group.pop()
                    group.append((k,a,n+size,token))
                else:group.append((kind,off,size,tok))
            self.groups+=len(group)
            self.jobs=group
            self.ready_at=t+8
        elif tx[0]==0xe1 and tx[1]==7:
            self.ready_at=t+8
        return data

class Trial(Wire):
    unmetered=True
    def start(self):
        self.uc.mem_write(self.symbols['nes_board_id'],b'\xa7')
        self.peer=Delayed()
        self.t=self.total=0
        self.cut=None
        self.trace=[]
        self.calls=[]
        self.start_session(early=True)
        self.ahead=0
        self.cursor=0
        self.index=0
        self.prepared=False
        self.in_lend=False
        self.count_lend=0
    def transfer(self,uc,addr,size,userdata):
        op=uc.mem_read(uc.reg_read(REGS[1]),1)[0]
        if op==0xd0 and self.index==len(self.blocks) and self.cursor<len(self.source):
            self.blocks=self.source[self.cursor]
            self.cursor+=1
            self.gen=self.cursor+904
            self.index=0
            self.prepared=False
        if op==0xd2 and self.cursor>self.peer.generation:
            self.ahead+=1
            if self.in_lend:self.count_lend+=1
        if op==0xd3:assert self.peer.generation==self.cursor
        if op!=0xe8 and op>=0xe0:self.in_lend=False
        before=self.peer.empty
        super().transfer(uc,addr,size,userdata)
        if op==0xe8:self.in_lend=self.peer.empty>before
    def play_frame(self,g):
        self.peer.generation=g
        self.peer.rearmed=False
        self.retired=True
        for i in range(len(self.source[g-1])+8+getattr(self,'extra_empty_steps',0)):
            if not self.call('nes_runtime165_step',[self.runtime]):
                assert self.cut=='rejected' and not self.peer.rearmed,(g,i,self.index,self.calls[-8:],self.peer.jobs[:2])
                rr=self.layout['nes_resident211']
                assert words(self,R+rr['fault'],1)
                assert not words(self,R+rr['resident'],288)
                assert words(self,R+rr['map_stale'],16)==(1<<128)-1
                return False
            if self.peer.rearmed:
                assert self.peer.active_gen==g and self.peer.sent==self.peer.retired
                return True
        raise AssertionError((g,self.index))
    def restart(self,source):
        self.start()
        self.blocks=[]
        self.source=source

def check(target,mode,layout,source):
    m=Trial(target,mode,layout)
    m.restart(source)
    for i in range(1,len(source)+1):assert m.play_frame(i)
    assert m.calls.count(0xea)==len(source)
    result=dict(frames=len(source),obj=m.peer.obj,groups=m.peer.groups,e8=m.calls.count(0xe8),
        empty=m.peer.empty,ea=m.calls.count(0xea),ahead=m.ahead,lent=m.count_lend)
    for fault in ('stop','identity'):
        m.restart(source)
        for i in (1,2):assert m.play_frame(i)
        cold=m.trace.copy()
        m.cut=fault
        assert not m.play_frame(3)
        m.restart(source)
        for i in (1,2):assert m.play_frame(i)
        assert m.trace==cold
        result[fault]=True
    print(next(p.name for p in target.parents if p.name.startswith('nes-window')),mode,result,flush=True)
    return result

def run(n=300):
    layout=Machine(baseline.LINK/'debug/link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
    result=[]
    from itertools import islice
    records=list(islice(pictures(),n))
    for phase in (0,1):
        source=[blocks(parts,generation=g) for g,(_,parts,_) in enumerate(records[phase::2],1)]
        row=[check(base,mode,layout,source) for base,mode in [(baseline.LINK,'debug'),(link(1304),'debug'),(link(1305),'debug'),(link(1304),'release'),(link(1305),'release')]]
        assert all(r==row[1] for r in row[2:])
        result.append(row[:2])
    if n==300:
        (root(1304)/'wire.json').write_text(json.dumps(result,indent=2))
if __name__=='__main__':run(*map(int,sys.argv[1:]))
