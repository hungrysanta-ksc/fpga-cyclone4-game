# SPDX-License-Identifier: MIT
"""Seven generations in one ARM session and one unreset 65816 session.
First two populate alternating banks. Hold input phase constant across builds.
The second pass charges measured head service and terminal ACK latency.
"""
from prepare_fps1406 import OUT,RTL,TREE,PREVIOUS,LAST05
from replay_fps1405 import flow,prev,patch,json,sys
from return_fps1405 import digest
from concurrent.futures import ProcessPoolExecutor
from collections import defaultdict,deque
from itertools import product
from pace_fps1378 import watch

def indices(end):
    # Bounds for larger skips. These are not physical generation IDs.
    if end==3350:return [3332,3334,3337,3341,3345,3347,3349]
    if end==3352:return [3335,3337,3340,3344,3347,3349,3351]
    if end==3349:return [3331,3333,3337,3341,3345,3347,3349]
    if end==3351:return [3333,3335,3339,3343,3347,3349,3351]
    return list(range(end-12,end+1,2))

def load(end):
    keys=indices(end)
    base=OUT/'bus'
    if end in (3347,3349,3351):
        # Adjacent phase control, same capture RTL, recorded D1 packets.
        base=OUT/'shifted'
    if end in (3350,3352):base=OUT/'mixed'
    seq,_,delays,dirty,*_=prev.source(base,keys)
    slots=[flow.schedule(base/'wide1',f'u{i}')[1] for i in keys]
    return prev.narrow(seq,dirty),delays[-1],slots,dirty

class Peer(prev.Probe):
    due=0
    def advance(self,t):
        if self.generation>=3 and self.profile and self.pending:
            if self.pending[-1][1][0]==3:
                seal=self.pending.pop()
                super().advance(self.start)
                self.pending.append(seal)
                if len(self.pending)>1:return
            else:t=self.start
        super().advance(t)
    def exchange(self,tx,t):
        rx=super().exchange(tx,t)
        if tx[0]==225 and self.generation>=3 and self.profile and tx[1]!=3:
            cost=self.profile[self.generation,tx[1],tx[2]].popleft()
            self.due=max(self.due,self.now)+round(cost*22/21.47727)
            self.pending[-1]=(self.due,self.pending[-1][1])
        return rx

class Chain(prev.Timestamp):
    def transfer(self,u,pc,size,user):
        op=u.mem_read(u.reg_read(flow.REGS[1]),1)[0]
        start=self.now+2*(self.insns-self.prior)
        src=getattr(self,'source',None)
        if src and op==208 and self.cursor>=2 and self.index==len(self.blocks) and (len(self.seals)<self.cursor or start<self.offer):
            self.source=src[:self.cursor]
        try:super().transfer(u,pc,size,user)
        finally:
            if src:self.source=src
        if op==225 and self.seals and self.now==self.seals[-1]:
            g=len(self.seals)
            if g>=2:
                self.until=self.now+self.lags.get(g,16000)*84
                self.origins[g+1]=self.until
                self.offer=self.until+self.offset*84
        if op==209:
            self.d1.setdefault(self.cursor,start)
        if op==211:
            self.commit[self.cursor]=self.now

def arm(fw,mode,samples,offset,prior):
    seq,delays,slots,dirty=samples
    t=Chain(fw,mode,flow.layout(fw,mode))
    t.change=round(flow.overhead(fw,mode)-31.3*84)
    t.bus1379=[];t.seals=[];t.sizes=[];t.offer=10**12;t.lag=16000;t.ready_us=0
    t.delays=delays;t.origins={};t.d1={};t.commit={};t.offset=offset
    t.lags={row['g']:round(1000*(row['ack']-row['seal_wire'])) for row in prior}
    t.restart(seq)
    peer=t.peer=Peer(slots[0],0,0)
    peer.profile=defaultdict(deque)
    for row in prior:
        for op,section,ticks in row['service']:
            if op!=3:peer.profile[row['g'],op,section].append(ticks)
    rows=[]
    for g in range(1,8):
        peer.slots=slots[g-1];peer.edges=[a for a,b in peer.slots]
        peer.stats.clear()
        edge=len(getattr(t,'edges',[]))
        assert t.play_frame(g) and peer.active_gen==g and peer.sent==peer.retired
        assert not peer.jobs
        if g<=2:continue
        origin=t.origins[g]
        assert t.d1[g]>=origin+84*offset,(g,t.d1,origin,t.offer)
        def ms(x):return round((x-origin)/84000,5)
        def pm(x):return round(x/22000-origin/84000,5)
        tiles=[dict(bytes=v['size'],ready=pm(v['ready']),submit=pm(v['submit']),first_e8=pm(v['first']))
               for (k,_),v in peer.samples.items() if k==g]
        rows.append(dict(g=g,first_d1=ms(t.d1[g]),commit=ms(t.commit[g]),seal_wire=ms(t.seals[-1]),
                         e9=[ms(q[2]) for q in t.edges[edge:] if q[0]==233],tiles=tiles,
                         e8=peer.e8.get(g,{}),reads=dict(peer.stats)))
    assert not any(peer.profile.values())
    assert t.calls.count(234)==7 and t.calls.count(209)==t.calls.count(210)==sum(map(len,seq))
    return t,rows,digest(t.trace,7)

def run_cpu(fw,mode,t,rows,dest,stream):
    spi=flow.overhead(fw,mode)/84
    def ticks(z):return round(z*21.47727)
    packets=[q for q in t.trace if q[0]==225]
    ends=[b for op,a,b,n in t.edges if op==225]
    schedule=[];last_tile=0;first=1
    for j,(tx,end) in enumerate(zip(packets,ends,strict=True),1):
        op=tx[1];g=int.from_bytes(tx[9:11],'little')
        if op==1:first=j;last_tile=0
        if g<3:continue
        gate=max(j-4,last_tile if op==7 else 0)
        if op==7:last_tile=j
        when=ticks((end-t.origins[g])/84)
        assert when>=0
        wait=ticks(2*spi+8*(20+len(tx))/5.25)
        schedule.append(f'[{j}]={{{when},{gate if gate>=first else 0},{wait}}}')
    def hook(script):
        s=watch(script).replace('generation==2','(generation or 0)>=2').replace('generation~=2','(generation or 0)<2')
        assert s.count('if not packet then')==1
        s='LAST=7;local plan={'+','.join(schedule)+'};local done={};local zero,late=0,0\n'+s
        s=s.replace('event("final",generation)','zero=emu.getState().masterClock;late=0;event("final",generation)')
        s=s.replace('event("retire",index','done[index]=emu.getState().masterClock;event("retire",index')
        return s.replace('if not packet then',"""
    if not packet and generation and generation>=2 then
      local spec=assert(plan[index+1])
      local target=zero+spec[1]+late
      if spec[2]>0 then
        local stall=math.max(0,assert(done[spec[2]])+spec[3]-target)
        late=late+stall
        target=target+stall
      end
      if emu.getState().masterClock<target then return 0 end
    end
    if not packet then""")
    class Captured:
        def __init__(self,*args):self.uc=t.uc;self.symbols=t.symbols;self.trace=t.trace
        def restart(self,seq):assert stream is seq
        def play_frame(self,g):return len(t.seals)==7
    with patch.object(flow.consumer,'Trial',Captured):
        flow.consumer.run(fw,mode,stream,None,dest,board=160,sink=RTL/TREE/'sink-program.hex',instrument=hook)
    events=[(k,*map(int,a)) for k,*a in (s.split() for s in (dest/'events').read_text().splitlines())]
    ends=[e[1] for e in events if e[0]=='final']
    assert len(ends)==7
    for row in rows:
        g=row['g'];base,final=ends[g-2:g]
        local=[e for e in events if base<e[1]<=final]
        ms=lambda v:round((v-base)/21477.27,5)
        head=[e for e in local if e[0]=='head']
        ret=[e for e in events if e[0]=='retire' and e[-1]==g]
        assert all(a[3:]==b[3:] for a,b in zip(head,ret,strict=True))
        row['service']=[(a[4],a[5],b[1]-a[1]) for a,b in zip(head,ret)]
        seal=head[-1][1]
        assert head[-1][4]==3 and ms(seal)+.001>=row['seal_wire']
        returns=[ms(e[1]) for e in ret if e[4]==7]
        assert len(returns)==len(row['tiles'])
        starts=[e for e in local if e[0]=='start']
        stops=[e for e in local if e[0]=='enddma']
        dma=[(ms(a[1]),ms(b[1]),*a[2:]) for a,b in zip(starts,stops,strict=True)]
        pub=next(e for e in local if e[0]=='publish' and e[1]>seal)
        assert stops[-1][1]<pub[1]<final
        previous=max(e[1] for e in events if e[0]=='publish' and e[1]<base)
        row.update(vb=round((pub[1]-previous)/357366),ack=ms(final),publish=ms(pub[1]),
                   line=pub[2],seal=ms(seal),returns=returns,dma=dma,
                   pre=sum(e[4] for e in starts if e[1]<seal),post=sum(e[4] for e in starts if e[1]>=seal))

def job(case):
    name,mode,end,offset=case
    fw={'prior':PREVIOUS,'clean':LAST05/'clean'}.get(name,OUT/name)
    folder=OUT/'chain'/name/f'{mode}-{end}-{offset}'
    result=folder/'sequence.json'
    if result.exists():return
    samples=load(end)
    previous=[]
    data=dict(inputs=indices(end),groups=samples[3])
    for stage in ('initial','feedback'):
        t,rows,check=arm(fw,mode,samples,offset,previous)
        if previous:assert check==data['identity']
        data['identity']=check
        run_cpu(fw,mode,t,rows,folder/stage,samples[0])
        data[stage]=previous=rows
        print(name,mode,end,offset,stage,[(r['vb'],round(r['ack'],2),r['post']) for r in rows],flush=True)
    result.write_text(json.dumps(data,indent=2))

if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(job,product(sys.argv[1].split(','),sys.argv[2].split(','),map(int,sys.argv[3].split(',')),map(int,sys.argv[4:]))))
