# SPDX-License-Identifier: MIT
"""Fixed input availability and final receipt times. Not a PPU, CPI or FPS model."""
from stage_nes_slots1307 import trial,link,root,base
from galaga1306 import previous,pictures
from wire_galaga1306 import layout
from wait_galaga1306 import Timing,UC_HOOK_MEM_READ,REGS,W,Trial,blocks
from run_nes_input_arm1192 import Receiver
import struct,json,sys

class Probe(Timing):
    def clock(self,uc,access,address,size,value,user):
        self.now+=1
        uc.mem_write(address,struct.pack('<I',(self.now*84)&0xffffffff))
        if self.abort and self.seal and self.now-self.seal>=self.abort:
            self.cut='rejected'
            uc.mem_write(W-8,b'\0')
    def status(self):
        if (self.cursor==2 and (not self.seal or self.sampled-self.seal<self.due)) or (
            self.cursor==1 and self.sampled<self.front):
            saved=self.blocks
            self.blocks=[]
            result=Receiver.status(self)
            self.blocks=saved
            return result
        return Receiver.status(self)
    def transfer(self,uc,addr,size,userdata):
        ptr=uc.reg_read(REGS[1])
        op,kind=uc.mem_read(ptr,2)
        n=uc.reg_read(REGS[3])
        self.sampled=self.now # both D0 and E0 snapshot on command, before the reply
        if op==208:assert 0x20000000<=ptr<0x20040000
        if op==224 and self.seal and self.now-self.seal>=self.receipt:
            assert self.peer.pending[-1][1][0]==3
            self.peer.pending[-1]=(self.t+1,self.peer.pending[-1][1])
        if op==209 and self.cursor==1 and self.first is None:
            self.first=self.now
            self.polls=self.calls.count(208)
        self.now+=round(31+8*n/5.25)
        Trial.transfer(self,uc,addr,size,userdata)
        if op==225 and kind==3:
            self.seal=self.now
            self.marker=len(self.calls)
            self.peer.pending[-1]=(1<<30,self.peer.pending[-1][1])
        if op==224 and self.seal:
            if self.initial is None:self.initial=self.now-self.seal
            if not self.peer.pending:self.final=self.now-self.seal
    def sample(self,source,front,receipt,due,abort=0):
        self.seal=self.now=self.abort=0
        self.first=self.initial=self.final=None
        self.restart(source)
        self.front=self.now+front
        self.receipt=receipt
        self.due=due
        self.abort=abort
        self.peer.generation=1
        for i in range(500):
            if self.first is not None:break
            assert self.call('nes_runtime165_step',[self.runtime])
        assert self.first is not None
        if abort:
            assert not self.play_frame(1) and 234 not in self.calls
            return True
        assert self.play_frame(1) and self.calls.count(234)==1 and self.final>=receipt
        ops=self.calls[self.marker:]
        return dict(first_d1_lag=self.first-self.front,front_d0=self.polls,
                    seal_d0=ops.count(208),seal_e0=ops.count(224),borrowed=ops.count(209),
                    first_e0=self.initial,ack_lag=self.final-receipt)

def main():
    offsets=layout()
    stream=pictures()
    source=[blocks(next(stream)[1],generation=g) for g in (1,2)]
    result={}
    for ed,target in [(1305,previous(1305)),(1306,base.link()),(1307,link(1307)),(1308,link(1308))]:
        for mode in ('debug','release'):
            t=Probe(target,mode,offsets)
            t.uc.hook_add(UC_HOOK_MEM_READ,t.clock,begin=0xe0001004,end=0xe0001004)
            t.uc.mem_write(t.symbols['nes_cost471_available'],struct.pack('<I',1))
            stats={}
            for delay in (0,300,3000,10000):
                stats['front'+str(delay)]=t.sample(source,delay,3000,100000)
            for ready in (0,1500,2940,3060):
                stats['overlap'+str(ready)]=t.sample(source,0,3000,ready)
            # Sweep availability either side of the receipt. A next-frame
            # input burst may defer an ACK even if it arrives during D0.
            edge=[t.sample(source,0,3000,3000+i) for i in range(-150,151,10)]
            stats['edge']=dict(count=len(edge),over_1ms=sum(a['ack_lag']>1000 for a in edge),
                max_lag=max(a['ack_lag'] for a in edge),ack_us=[a['ack_lag'] for a in edge])
            samples=[t.sample(source,0,receipt,100000) for receipt in range(1000,6001,100)]
            stats['idle_sweep']=dict(cases=len(samples),e0=sum(a['seal_e0'] for a in samples),
                d0=sum(a['seal_d0'] for a in samples),max_ack_lag=max(a['ack_lag'] for a in samples))
            assert t.sample(source,0,5000,100000,abort=700)
            stats['stop']=True
            print(ed,mode,stats['front3000'],stats['idle_sweep'],flush=True)
            if mode=='debug':result[ed]=stats
            else:assert stats==result[ed]
    for delay in (0,300,3000,10000):
        key='front'+str(delay)
        for k in ('front_d0','first_d1_lag'):
            assert result[1305][key][k]==result[1307][key][k]==result[1308][key][k]
        assert result[1306][key]['first_e0']==result[1308][key]['first_e0']
    assert result[1308]['idle_sweep']['e0']<result[1307]['idle_sweep']['e0']
    assert result[1308]['overlap0']==result[1307]['overlap0']
    (root(1308)/trial(1308)/'command.json').write_text(json.dumps(result,indent=2))
if __name__=='__main__':main()
