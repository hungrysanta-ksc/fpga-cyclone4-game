# SPDX-License-Identifier: MIT
"""Run two complete cold frames. A timed SPI peer supplies ACKs, not PPU pixels."""
from edge_galaga1309 import scenes,layout,link,oldlink,blocks,ROOT,sys,json
from interval_galaga1307 import Probe,UC_HOOK_MEM_READ,Receiver,struct

class Pair(Probe):
    def status(self):
        if self.peer.generation>1:return Receiver.status(self)
        return super().status()

    def both(self,stream,receipt,due):
        state=self.sample(stream,0,receipt,due)
        first=self.seal
        self.seal=0
        self.final=self.initial=None
        assert self.play_frame(2) and self.calls.count(234)==2
        assert self.peer.sent==self.peer.retired
        assert self.final>=receipt
        return [state['borrowed'],state['ack_lag'],self.seal-first,self.seal+self.final-first]

def check(trial):
    a=layout()
    data=iter(scenes())
    inputs=[blocks(next(data)[1],generation=k) for k in range(1,4)]
    results={}
    for key,target in [('1308',oldlink(1308)),('1309',link(trial))]:
        for mode in ('debug','release'):
            t=Pair(target,mode,a)
            t.uc.hook_add(UC_HOOK_MEM_READ,t.clock,begin=0xe0001004,end=0xe0001004)
            t.uc.mem_write(t.symbols['nes_cost471_available'],struct.pack('<I',1))
            r={}
            for receipt in (1000,3000,6000,9000,12000,16667):
                for due in (0,receipt//2,receipt-50,receipt+50):
                    r[f'{receipt}-{due}']=t.both(inputs,receipt,due)
            assert t.sample(inputs,0,5000,0,abort=1500)
            results[key+mode]=r
    for mode in ('debug','release'):
        for col in (1,2,3):
            diff=[results['1309'+mode][k][col]-v[col] for k,v in results['1308'+mode].items()]
            print(mode,col,min(diff),max(diff),sum(diff),sum(v<0 for v in diff),sum(v>0 for v in diff))
            if col==1:assert max(diff)<=0 and min(diff)<0
            if col==3:assert sum(v<0 for v in diff)==19 and max(diff)<=180
    # A DWT read in the debug peak recorder is charged one microsecond.
    for k,row in results['1309debug'].items():
        assert [v-w for v,w in zip(row,results['1309release'][k])]==[0,0,1,1]
    verify(trial,a,inputs)
    (ROOT/trial/'pair.json').write_text(json.dumps(results,indent=2))

def verify(trial,a,inputs):
    from decode_cart1155 import peaks1309
    from interval_galaga1307 import Trial,W
    from galaga1306 import pictures
    from wire_galaga1306 import change
    from itertools import islice
    t=Trial(link(trial),'debug',a)
    s=next(scenes())[1]
    addr=t.symbols['ptrcache']
    t.uc.mem_write(addr+7328,b'\\xff'*244)
    t.uc.mem_write(0xe0001004,struct.pack('<I',0xffff0000))
    t.restart([blocks(s,generation=i) for i in range(1,25)])
    # The wrap fixture steps DWT only at frame boundaries. Leave polling
    # on the bounded no-clock guard here; both() drives a running clock.
    t.uc.mem_write(W-64,bytes.fromhex('0048704700000000'))
    t.uc.mem_write(t.runtime+16,struct.pack('<I',(W-64)|1))
    now=0xffff0000
    for i in range(24):
        now+=84000*(35 if i%2==0 else 28)
        t.uc.mem_write(W-60,struct.pack('<I',500*(i//2)))
        t.uc.mem_write(0xe0001004,struct.pack('<I',now&0xffffffff))
        assert t.play_frame(i+1)
    peaks=peaks1309(t.uc.mem_read(addr,7616),lambda x:x/84000)
    print('peaks',peaks[:2],peaks[-1:],flush=True)
    assert [p['frame'] for p in peaks]==list(range(1,25,2))
    assert all(p['gap_ms']==35 for p in peaks)
    # The original 1306 fixture fixes the raster placement. Repeat the
    # transition with the actual coarse Y at the top of the captured screen.
    data=list(islice(pictures(),94,112))
    for k,p,_ in data:
        if k<=1000:
            p[4]=[(v&~0x7be0)|(((29+(r>>3))%30)<<5)|((r&7)<<12)|
                  (((29+(r>>3))//30)<<11) for v,r in zip(p[4],p[1])]
    for phase in range(2):
        old=change(oldlink(1308),'debug',data[phase:16:2],a)
        for mode in ('debug','release'):
            new=change(link(trial),mode,data[phase:16:2],a)
            assert old[2:]==new[2:] and new[3]['wire']==1982
            print('transition',phase,mode,[i['wire'] for i in new])
    # Interrupt a rotating map and verify a cold restart of both banks.
    stream=list(islice(scenes(),0,20,2))
    source=[blocks(p,generation=g) for g,(_,p,_) in enumerate(stream,1)]
    for mode in ('debug','release'):
        for failure in ('stop','identity'):
            m=Trial(link(trial),mode,a)
            m.restart(source)
            for i in (1,2):assert m.play_frame(i)
            cold=m.trace.copy()
            for i in range(3,7):assert m.play_frame(i)
            m.cut=failure
            assert not m.play_frame(7) and m.calls.count(234)==6
            m.restart(source)
            for i in (1,2):assert m.play_frame(i)
            assert m.trace==cold
    print('PASS peak wrap, transition, STOP, identity and cold replay')

if __name__=='__main__':check(sys.argv[1])
