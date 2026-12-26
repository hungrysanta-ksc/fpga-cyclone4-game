# SPDX-License-Identifier: MIT
"""Separate sender and consumer effects on identical data. No physical FPS inference."""
from prepare_fps1388 import LAST as OUT,RTL
from prepare_fps1389 import BASE,OUT as NOW
import capture_fps1389
from pace_fps1374 import v
from bus_fps1387 import cases,fields,state
from sweep_fps1382 import Probe,flow
from unittest.mock import patch
from pathlib import Path
import json,sys
from hashlib import sha256


class Timestamp(flow.Track):
    def __init__(self,*a,**kw):
        super().__init__(*a,**kw)
        v.write(self,self.symbols['nes_cost471_available'],1)
    def count(self,u,addr,size,user):
        super().count(u,addr,size,user)
        if self.insns-getattr(self,'tick',0)>=32 or self.insns<getattr(self,'tick',0):
            self.tick=self.insns
            v.write(self,0xe0001004,self.now+2*(self.insns-self.prior))
    extra_empty_steps=1600  # allow polling after the prior ACK at 16 ms
    def transfer(self,u,pc,size,user):
        if not hasattr(self,'edges'):self.edges=[]
        n=u.reg_read(flow.REGS[3])
        super().transfer(u,pc,size,user)
        self.edges.append((self.spi_op,self.spi_start,self.now,n))

def split(t,n):
    edges=t.edges
    i=[j for j,q in enumerate(edges) if q[0]==209][-n]
    j=max(j for j,q in enumerate(edges[:i]) if q[0]==210)
    k=max(j for j,q in enumerate(edges) if q[0]==210)
    assert edges[k+1][0]==208
    blocks=edges[i:k+2]
    start=edges[i][1]
    end=edges[k+1][2]
    assert start>=t.offer and edges[i-1][0] in (208,224,234)
    count=lambda op:sum(q[0]==op for q in blocks)
    cost=lambda op:sum(b-a for code,a,b,_ in blocks if code==op)
    us=lambda c:round(c/84,3)
    restore=[y[1]-x[2] for x,y in zip(blocks,blocks[1:]) if x[0]==209 and y[0]==210]
    assert len(restore)==count(209)==count(210)==n
    d0=sum(code==208 and a>=t.seals[1] for code,a,b,_ in edges[j+1:i])
    assert count(208)>=n
    return dict(blocks=n,first_d1_after_offer_us=us(start-t.offer),d0_before_d1=d0,
        d0_between=count(208),d0_us=us(cost(208)),d1_us=us(cost(209)),d2_us=us(cost(210)),
        d1_bytes=sum(q[3] for q in blocks if q[0]==209),restore_before_d2_us=us(sum(restore)),
        other_us=us(end-start-sum(cost(op) for op in (208,209,210))-sum(restore)),
        d1_to_confirm_us=us(end-start),last_confirm_after_ack_us=us(end-t.seals[1]-t.lag*84))

def measure(fw,mode,seq,slots,delays,ready,dest=None):
    with patch.object(flow,'Track',Timestamp),patch.object(flow,'ClockPeer',Probe):
        r,times,t=flow.run(fw,mode,seq,16000,ready,slots,delays)
    r['input']=split(t,len(seq[-1]))
    r['queries']=t.peer.e8.get(3,{})
    tiles=r['tiles']=[v for (g,_),v in t.peer.samples.items() if g==3]
    if tiles:
        r['tile_bytes']=sum(q['size'] for q in tiles)
        r['producer_ms']=round((tiles[-1]['ready']-tiles[0]['issued'])/22000,4)
    # An earlier start can move a whole map packet across a tile return.
    # Compare full E9/EA order and E1 payload multiset independently of the
    # E1 sequence byte and trailing CRC, also checked by the queue peer.
    payloads=sorted(bytes(x[:3]+x[4:-2]) for x in t.trace if x[0]==225)
    r['payloads']=sha256(b''.join(sha256(x).digest() for x in payloads)).hexdigest()
    r['tile_order']=sha256(b''.join(x for x in t.trace if x[0]!=225)).hexdigest()
    r['consumer']=None
    if dest is not None:
        class Captured:
            def __init__(self,*args):
                self.uc=t.uc;self.symbols=t.symbols;self.trace=t.trace
            def restart(self,stream_in):assert stream_in is seq
            def play_frame(self,i):return len(t.seals)==3
        with patch.object(flow.consumer,'Trial',Captured):
            v=flow.timed(fw,seq,dest,times,flow.overhead(fw,mode)/84,0,round(r['first']),mode)
        r['consumer']={k:v[k] for k in ('vb','line','pub','seal_head','ack_interval_ms','preseal','pub_to_ack','active_dma','dma','beam','seal_last_read')}
        events=[q.split() for q in (dest/'events').read_text().splitlines()]
        heads={int(q[3]):int(q[1]) for q in events if q[0]=='head' and q[4]=='7' and q[-1]=='3'}
        done={int(q[3]):int(q[1]) for q in events if q[0]=='retire' and q[4]=='7' and q[-1]=='3'}
        assert len(heads)==len(done)==len(tiles)
        r['service_ms']=round(sum(done[k]-h for k,h in heads.items())/21477.27,4)
        post=[(a,b) for a,b,*_ in v['dma'] if a>=v['seal_head']]
        r['post_dma_ms']=round(sum(b-a for a,b in post),4)
        r['seal_to_dma_ms']=round(post[0][0]-v['seal_head'],4)
        r['post_dma_other_ms']=round(v['pub']-post[0][0]-r['post_dma_ms'],4)
    return r

def source(root,nums):
    def parts(k):return fields(k,OUT=root/'wide1',edition=1117)
    def pattern(k):return (capture_fps1389.state if root==NOW/'bus' else state)(k)[784:4880]
    keys=['u'+str(i) for i in nums]
    streams=[json.loads((root/q/'d1.json').read_bytes()) for q in (('old','new') if root==RTL else [keys[-1]])]
    for k in keys:
        if root==RTL:assert [v for _,v in streams[0][k]]==[v for _,v in streams[1][k]]
    with patch.dict(flow.wire,streams[0]),patch.object(flow,'parts',parts),patch.object(flow.ref,'pattern',pattern):
        seq,_,_=flow.frames(nums[-1],sequence=nums)
    writes=json.loads((OUT/'capture/writes.json').read_bytes())
    changed=[]
    for i,(x,y) in enumerate(zip(nums,nums[1:]),1):
        # The mask is based on writes even when an identical byte was stored.
        gs={a>>7 for f,a,*_ in writes if x<=f<y}
        changed.append(sorted(gs))
        left,right=map(pattern,keys[i-1:i+1])
        assert {j>>7 for j in range(4096) if left[j]!=right[j]}<=gs
        flags=((1<<48)|(next(iter(gs))<<4) if len(gs)==1 else
               ((255^sum(17<<p for p in {g>>3 for g in gs}))<<4)|(int(not gs)<<3))
        h=bytearray(seq[i][0])
        val=int.from_bytes(h[4:12],'big')
        assert val>>48==0x2234
        h[4:12]=((val&~4088)|flags).to_bytes(8,'big')
        seq[i][0]=bytes(h)
    delays=[[[c for c,_ in s[k]] for k in keys] for s in streams]
    slots=flow.schedule(root/'wide1',keys[-1])[1]
    return seq,slots,delays,changed,parts,pattern


def narrow(seq,changes):
    s=[]
    for frame,gs in zip(seq,[list(range(32)),*changes],strict=True):
        pages=255^sum(1<<p for p in {g>>2 for g in gs})
        flags=gs[0]<<4 if len(gs)==1 else (pages<<4)|8
        h=bytearray(frame[0])
        v=int.from_bytes(h[4:12],'big')
        h[4:12]=((v&~4088)|(1<<48)|flags).to_bytes(8,'big')
        s.append([bytes(h),*frame[1:]])
    return s


def run(trial,end,ready,mode):
    nums=next(c for c in (*cases,(2313,2315,2319)) if c[-1]==end)
    seq,slots,d,dirty,part,pattern=source(NOW/'bus' if end==2319 else RTL,nums)
    seq=narrow(seq,dirty)
    report=dict(frames=nums,groups=dirty,offer_us=ready,mode=mode)
    label=f'{end}-{ready}-{mode}'
    for name,fw in [('before',BASE),('after',trial)]:
        row=report[name]=measure(fw,mode,seq,slots,d[-1],ready,trial/'consumer'/(label+'-'+name))
        c=row['consumer']
        print(label,name,row['input']['d0_before_d1'],row['d2'],row['seal'],row.get('tile_bytes'),c['vb'],c['line'],c['ack_interval_ms'],flush=True)
    assert report['before']['tile_order']==report['after']['tile_order']
    (trial/(label+'.json')).write_text(json.dumps(report,indent=2))
if __name__=='__main__':
    for arg in sys.argv[2:]:
        end,ready=map(int,arg.split('/'))
        for mode in ('debug','release'):run(NOW/sys.argv[1],end,ready,mode)
