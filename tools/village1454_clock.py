# SPDX-License-Identifier: MIT
"""Replay 5106b981 captured town frames on the linked RUN at injected ticks.
The skips are generation IDs on valid frames, not deliberate SPI packet loss.
"""
import json
from village1454 import OUT,wire,layout,samples
from wire_galaga1304 import Trial,Wire,REGS,R
from check_nes_hybrid1275 import W,V,L,RECEIVER,SPI


class Clock(Trial):
    def start_session(self,early=False):
        self.uc.mem_write(self.symbols['nes_board_id'],bytes([self.board]))
        self.runtime=0x20030000
        self.ctx=0x20032000
        stub=W-16
        # ldr r0,[r0,#4]; bx lr. ldrb r0,[r0]; bx lr.
        self.uc.mem_write(stub,b'\x40\x68\x70\x47\x00\x78\x70\x47')
        self.uc.mem_write(self.ctx,b'\x01'+bytes(7))
        self.began=bool(self.call('nes_runtime165_begin',
            [self.runtime,RECEIVER,V,L,SPI|1,stub|1,stub+5,self.ctx,self.limit,R,1,1]))
        self.token=0

    def transfer(self,uc,addr,size,userdata):
        op=uc.mem_read(uc.reg_read(REGS[1]),1)[0]
        if op==0xd0 and self.index==len(self.blocks) and self.cursor<len(self.source):
            self.blocks=self.source[self.cursor]
            self.gen=self.generations[self.cursor]+904
            self.cursor+=1
            self.index=0
            self.prepared=False
        if op==0xd3:assert self.gen-904==self.peer.generation
        return Wire.transfer(self,uc,addr,size,userdata)

    def step(self,i,tick):
        g=self.generations[i]
        self.peer.generation=g
        self.peer.rearmed=False
        self.retired=True
        self.uc.mem_write(self.ctx+4,tick.to_bytes(4,'little'))
        for n in range(len(self.source[i])+8):
            if not self.call('nes_runtime165_step',[self.runtime]):return False
            if self.peer.rearmed:
                assert self.peer.active_gen==g and self.peer.sent==self.peer.retired
                assert self.peer.last[:2]==b'\x01\x03'
                assert int.from_bytes(self.peer.last[8:10],'little')==g
                return True
        raise AssertionError((g,tick,self.index,self.calls[-4:]))


def probe(key,mode,board,limit,ticks,stopat=None):
    root=OUT.parent/key
    m=Clock(root,mode,layout(root,mode))
    m.generations=[1,2,4,5,8]
    m.board=board
    m.limit=limit
    source=[wire.rebind(b,g,masks[i]) for i,(g,b) in enumerate(zip(m.generations,sources))]
    m.restart(source)
    result=dict(variant=key,mode=mode,board=board,limit=limit,begin=m.began,ticks=ticks,displayed=[])
    if stopat=='begin':
        assert not m.began
        return result
    assert m.began
    for i,tick in enumerate(ticks):
        pos=len(m.calls)
        if not m.step(i,tick):
            assert tick==stopat and pos==len(m.calls),(result,tick,m.calls[-5:])
            result['deadline']=tick
            break
        result['displayed'].append(m.generations[i])
    else:
        assert stopat is None
        pos=len(m.calls)
        m.uc.mem_write(m.ctx,b'\0')
        assert not m.call('nes_runtime165_step',[m.runtime]) and pos==len(m.calls)
        result['stop']=True
    result.update(sent=m.peer.sent,returned=m.peer.retired,e8=m.calls.count(0xe8),ea=m.calls.count(0xea))
    assert result['sent']==result['returned'] and result['e8']>0 and result['ea']==len(result['displayed'])
    assert result['displayed']==[int.from_bytes(t[1:3],'little') for t in m.trace if t[0]==0xea]
    return result


if __name__=='__main__':
    _,sources,masks=samples(1)
    later=[0,5999,6000,12000,360000]
    cases=[('candidate','debug',200,6000,[0,3,6,9,12]),
           ('candidate','debug',200,6000,later,6000),
           ('candidate','debug',200,0,[],'begin'),
           ('candidate','release',200,0,later),
           ('long','debug',200,0,later),
           ('long','debug',198,0,[],'begin'),
           ('long','debug',200,6000,later,6000)]
    report=[]
    for args in cases:
        data=probe(*args)
        print(data,flush=True)
        report.append(data)
    (OUT/'clock.json').write_text(json.dumps(report,indent=2)+'\n')
