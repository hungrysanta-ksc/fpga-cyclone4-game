# SPDX-License-Identifier: MIT
"""Real NROM ARM code with controlled receipt and input availability. No CPU timing claim."""
import json,sys,struct
from decode_cart1155 import peaks1309
from interval_galaga1307 import Probe,Receiver,REGS,W
from edge_galaga1309 import scenes,layout,blocks,Trial
from stage_nes_slots1310 import ROOT,link,prev
from test_nes_input1195 import compressed

def compact(p,g):
    # Use legal 64-word blocks and sequential raster records, not a dump
    # of the unavailable physical D1 payload. Validate against literal E1.
    raw=blocks(p,generation=g)
    commit=raw.pop()
    data=b''.join(raw)
    out=[]
    for i in range(0,len(p[0]),64):
        b=compressed(i,p[0][i:i+64])
        out.append((data[:12] if not i else b'')+b[:2]+struct.pack('>H',g)+b[4:])
    at=12+6*len(p[0])
    assert not p[3] and not p[7] and len(p[5])==32
    tail=[data[at+i:at+i+12] for i in range(0,336,12)]
    at+=336
    for _ in p[2]:
        tail.append(data[at:at+11])
        at+=11
    tail.append(struct.pack('>HHQ',0xfcdf,g,p[4][0]))
    at+=224*11
    assert len(data)-at==72
    tail.extend(data[i:i+12] for i in range(at,len(data),12))
    out.append(b'')
    for item in tail:
        if len(out[-1])+len(item)>256:out.append(b'')
        out[-1]+=item
    return out+[commit]

class Tail(Probe):
    def status(self):
        if self.cursor==4 and self.peer.generation==3 and (not self.seal or self.sampled-self.seal<self.due):
            saved=self.blocks
            self.blocks=[]
            answer=Receiver.status(self)
            self.blocks=saved
            return answer
        return Receiver.status(self)

    def transfer(self,uc,addr,size,userdata):
        op=uc.mem_read(uc.reg_read(REGS[1]),1)[0]
        g=getattr(self,"cursor",0)
        index=self.index
        if g==4 and op==211:assert self.calls.count(234)==3
        super().transfer(uc,addr,size,userdata)
        if g==4 and op==209 and index==17 and self.fail_at and self.peer.generation==3:
            if self.fail_at=='stop':uc.mem_write(W-8,b'\0')
            else:
                rx=uc.reg_read(REGS[2])+1
                uc.mem_write(rx,bytes([uc.mem_read(rx,1)[0]^1]))
            self.cut='rejected'
        if g==4 and op==210:
            if self.prepared:self.commit=self.now
            else:self.end=self.now

    def test(self,src,receipt,due,fault=None):
        self.now=self.seal=self.abort=0
        self.first=self.initial=self.final=None
        self.fail_at=fault
        self.restart(src)
        self.due=due
        for i in range(1,5):
            self.receipt=receipt if i==3 else 500
            self.initial=self.final=None
            self.seal=0
            if i==3 and fault:
                assert not self.play_frame(i) and self.cut=='rejected' and self.calls.count(234)==2
                return
            assert self.play_frame(i)
            if i==3:
                seal=self.seal
                ack=seal+self.final
                borrowed=self.calls[self.marker:].count(209)
        assert self.calls.count(234)==4 and self.peer.sent==self.peer.retired
        assert self.end<self.commit and self.commit>ack
        return dict(borrowed=borrowed,ack_lag=ack-seal-receipt,end_d2=self.end-ack,
            commit=self.commit-ack,seal_to_commit=self.commit-seal,seal_to_ack4=self.seal+self.final-seal)

def main(trial):
    a=layout()
    data=[(k,p) for k,p,_ in scenes() if 3419<=k<=3426]
    result={}
    for phase in range(2):
        part=data[phase::2]
        source=[compact(p,g) for g,(_,p) in enumerate(part,1)]
        plain=[blocks(p,generation=g) for g,(_,p) in enumerate(part,1)]
        for key,target in [('old',prev.link('rows04')),('new',link(trial))]:
            for mode in ('debug','release'):
                ref=Trial(target,mode,a)
                ref.restart(plain)
                for i in range(1,5):assert ref.play_frame(i)
                t=Tail(target,mode,a)
                # MMIO avoids a nested mem_write from the READ hook in a
                # Thumb IT block. Charge the same 1 us per DWT read.
                t.uc.mem_unmap(0xe0001000,4096)
                def read(u,offset,size,user):
                    assert offset==4 and size==4
                    t.now+=1
                    return (t.now*84)&0xffffffff
                t.uc.mmio_map(0xe0001000,4096,read,None,None,None)
                t.uc.mem_write(t.symbols['nes_cost471_available'],struct.pack('<I',1))
                stats={}
                for receipt in (3000,6000,9000,12000,16667):
                    for due in (0,receipt//2,receipt+50):
                        row=t.test(source,receipt,due)
                        assert t.trace==ref.trace
                        if key=='new' and mode=='debug':
                            peaks=peaks1309(t.uc.mem_read(t.symbols['ptrcache'],7616),lambda x:x/84000,1310)
                            assert len(peaks)==1 and peaks[0]['wire_done_to_ack_ms']>0
                            assert peaks[0]['data_ms']>0 and peaks[0]['seal_entry_to_wire_done_ms']>0
                        stats[f'{receipt}-{due}']=row
                if key=='new':
                    for fault in ('stop','crc'):
                        t.test(source,16667,0,fault)
                        assert t.test(source,16667,0)==stats['16667-0'] and t.trace==ref.trace
                print(phase,key,mode,len(source[-1])-1,stats['16667-0'],flush=True)
                result[f'{phase}-{key}-{mode}']=stats
    for phase in range(2):
        for mode in ('debug','release'):
            old,new=[result[f'{phase}-{k}-{mode}'] for k in ('old','new')]
            diff=[old[k]['seal_to_ack4']-v['seal_to_ack4'] for k,v in new.items()]
            print(phase,mode,min(diff),max(diff),sum(v>0 for v in diff))
            assert max(diff)>0 and new['16667-0']['borrowed']>old['16667-0']['borrowed']
    (ROOT/trial/'input.json').write_text(json.dumps(result,indent=2))

if __name__=='__main__':main(sys.argv[1])
