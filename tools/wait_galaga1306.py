# SPDX-License-Identifier: MIT
"""Drive foreground D0 waits at a fixed readiness time, not a fixed number of polls."""
import sys,struct,json
from galaga1306 import link,previous,pictures,ROOT
from wire_galaga1306 import layout
from wire_galaga1304 import Trial,REGS,W,blocks
from unicorn import UC_HOOK_MEM_READ

class Timing(Trial):
    def clock(self,uc,access,address,size,value,user):
        self.now+=84
        uc.mem_write(address,struct.pack('<I',self.now&0xffffffff))
        if self.abort and self.now>=84*60:
            uc.mem_write(W-8,b'\x00')
    def status(self):
        if self.now<self.due or (self.hold and self.index==1):
            saved=self.blocks
            self.blocks=[]
            empty=super().status()
            self.blocks=saved
            return empty
        return super().status()
    def transfer(self,uc,addr,size,userdata):
        ptr=uc.reg_read(REGS[1])
        op=uc.mem_read(ptr,1)[0]
        if op==0xd0:
            assert 0x20000000<=ptr<0x20040000
            self.now+=84*43
        if op==0xd1:
            assert self.now>=self.due
            self.first=self.now
        super().transfer(uc,addr,size,userdata)

def trace(trial,offsets):
    from decode_cart1155 import switch1306
    t=Trial(link(trial),'debug',offsets)
    part=next(pictures())[1]
    t.restart([blocks(part,generation=g) for g in range(1,5)])
    # Fixed test tick inside the 15-20s bin and simulated 32-bit DWT wrap.
    t.uc.mem_write(W-64,bytes.fromhex('00487047dc050000'))
    t.uc.mem_write(t.runtime+16,struct.pack('<I',(W-64)|1))
    for g in range(1,5):
        t.uc.mem_write(0xe0001004,struct.pack('<I',((g-2)*84000)&0xffffffff))
        assert t.play_frame(g)
    records=switch1306(bytes(t.uc.mem_read(t.symbols['ptrcache'],7616)),4,lambda v:v/84000)
    assert [r['generation'] for r in records]==[1,2,3,4]
    assert all(r['gap_ms']==1 and r['tile_bytes']>0 for r in records[1:])
    print('trace wrap OK',records[-1])

def main(trial):
    offsets=layout()
    src=[blocks(next(pictures())[1],generation=1)]
    trace(trial,offsets)
    result={}
    for mode in ('debug','release'):
        for ed,target in [(1305,previous(1305)),(1306,link(trial))]:
            t=Timing(target,mode,offsets)
            t.uc.hook_add(UC_HOOK_MEM_READ,t.clock,begin=0xe0001004,end=0xe0001004)
            t.uc.mem_write(t.symbols['nes_cost471_available'],struct.pack('<I',1))
            def run(delay,abort=False,mid=False):
                t.now=t.first=t.due=0
                t.abort=t.hold=False
                t.restart(src)
                t.peer.generation=1
                if mid:
                    # No immediately ready metadata after the first POP.
                    t.due=0
                    t.hold=True
                    assert t.call('nes_runtime165_step',[t.runtime])
                    assert t.index==1
                    t.hold=False
                    t.first=t.now=0
                    t.calls=[]
                t.due=delay*84
                t.abort=abort
                for i in range(500):
                    if not t.call('nes_runtime165_step',[t.runtime]):
                        assert abort and not t.first and not t.calls.count(234)
                        return True
                    if t.first:break
                assert t.first and not abort and t.calls[-3:]==[209,210,208]
                return [t.calls.count(208)-1,t.first//84-delay]
            stats={str(wait):[run(wait),run(wait,mid=True)] for wait in (0,300,3000,10000)}
            if ed==1306:
                assert run(3000,abort=True)
                assert stats['0']==result['1305'+mode]['0']
                for key in ('300','3000','10000'):
                    for index in (0,1):
                        assert stats[key][index][0]<result['1305'+mode][key][index][0]
                        assert stats[key][index][1]<150
            result[str(ed)+mode]=stats
            print(ed,mode,stats)
    (ROOT/trial/'wait.json').write_text(json.dumps(result,indent=2))
if __name__=='__main__':main(sys.argv[1])
