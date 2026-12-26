# SPDX-License-Identifier: MIT
"""Replay identical inputs with one change per link. Separate polling from 65816 service."""
from prepare_fps1405 import PREVIOUS,OUT,BASE,LAST,RTL
import consumer_fps1371 as sink
import replay_fps1389 as prev, capture_fps1390 as cap
from replay_fps1389 import flow,patch,json,sys
from feedback_fps1384 import inputs
from concurrent.futures import ProcessPoolExecutor
from itertools import product

class Timed(prev.Timestamp):
    def transfer(self,u,pc,size,user):
        super().transfer(u,pc,size,user)
        if len(self.seals)==3 and self.now==self.seals[2]:
            # Fixed hold tests the cost of repeated E0, independent of consumer speed.
            self.until=self.now+16000*84

from replay_fps1391 import scene as prior_scene

def scene(end):
    if end in (2012,2014):
        import capture_fps1405
        with patch.object(prev,'NOW',OUT),patch.object(prev,'capture_fps1389',capture_fps1405):
            seq,slots,ds,dirty,*_=prev.source(OUT/'bus',(end-4,end-2,end))
        return prev.narrow(seq,dirty),slots,ds[-1]
    from test_fps1403 import LATE
    if end in LATE:
        seq,slots,ds,dirty,*_=prev.source(OUT.parent/'nes-window1403/bus',LATE[end])
        return prev.narrow(seq,dirty),slots,ds[-1]
    if end in (3043,3047,3049):
        import capture_fps1379
        sequence={3043:(3041,3042,3043),3047:(3042,3043,3047),3049:(3043,3047,3049)}[end]
        with patch.object(prev,'NOW',OUT),patch.object(prev,'capture_fps1389',capture_fps1379):
            seq,slots,ds,dirty,*_=prev.source(OUT.parent/'nes-window1401/bus',sequence)
        # The mask charges all CHR writes, even bytes that did not change.
        assert list(map(len,dirty))=={3043:[0,0],3047:[0,32],3049:[32,0]}[end]
        return prev.narrow(seq,dirty),slots,ds[-1]
    if end in (850,851,855,1584,1585,1588):
        from test_fps1398 import state
        from plan_cart1106 import fields
        # 850/1584 are exact repeats as a control, not new pin traces.
        twin=end in (850,1584)
        first,middle=(844,849) if end<1000 else (1579,1583)
        tail=middle if twin else end
        bus=OUT.parent/'nes-window1393/bus' if twin else LAST/'bus'
        data=json.loads((bus/f'u{tail}/d1.json').read_bytes())
        def parts(k):return fields(k,OUT=bus/'wide1',edition=1117)
        def pat(k):return state(k)[784:4880]
        assert pat(f'u{middle}')==pat(f'u{tail}')
        with patch.dict(flow.wire,data),patch.object(flow,'parts',parts),patch.object(flow.ref,'pattern',pat):
            seq,_,d=flow.frames(end,sequence=(first,middle,tail))
        return prev.narrow(seq,[list(range(32)),[]]),flow.schedule(bus/'wide1',f'u{tail}')[1],d
    if end not in (849,1583):return prior_scene(end)
    # Two warm targets then the first visible frame after 4096 CHR writes.
    # These are sampled frames, not cycle-aligned hardware generations.
    import capture_fps1373 as early, capture_fps1393 as later
    from plan_cart1106 import fields
    keys=(844,844,849) if end==849 else (1579,1579,1583)
    pins=LAST.parent/"nes-window1393"/'bus/wide1'
    data=json.loads((LAST.parent/"nes-window1393"/f'bus/u{end}/d1.json').read_bytes())
    def parts(k):return fields(k,OUT=pins,edition=1117)
    def pat(k):return (early if end==849 else later).state(k)[784:4880]
    with patch.dict(flow.wire,data),patch.object(flow,'parts',parts),patch.object(flow.ref,'pattern',pat):
        seq,_,d=flow.frames(end,sequence=keys)
    return prev.narrow(seq,[[],list(range(32))]),flow.schedule(pins,f'u{end}')[1],d
def detail(events):
    base,stop=[int(v[1]) for v in events if v[0]=='final'][-2:]
    offsets=lambda key:[round((int(v[1])-base)/21477.27,5) for v in events if v[0]==key and v[-1]=='3' and v[4]=='7']
    incoming,outgoing=offsets('head'),offsets('retire')
    assert len(incoming)==len(outgoing)
    return dict(tile_head_ms=incoming,tile_return_ms=outgoing)

def timing_phase(offer):
    # Offsets under 100 ms use the standard fixed 16 ms barrier.
    # 100000 + lead is a distinct replay with an earlier first D1.
    return (offer-100000,0) if offer>=100000 else (16000,offer)

def run(args):
    name,mode,pair=args
    end,ready=map(int,pair.split('/'))
    fw=PREVIOUS if name=='prior' else BASE if name=='base' else OUT/name
    seq,slots,d=scene(end)
    folder=OUT/'timing'/name/f'{end}-{ready}-{mode}'
    file=folder/'row.json'
    if end==1646:folder=folder.with_name(folder.name+'-dirty');file=folder/'row.json'
    if file.exists():return
    original=flow.run
    def observed(*args):
        lag,offer=timing_phase(ready)
        r,times,t=original(*args[:3],lag,offer,*args[5:])
        r['lag_us']=lag
        r['offer_us']=offer
        e=t.edges
        origin=t.seals[1]+t.lag*84
        r['e9_us']=[round((b-origin)/84,3) for op,a,b,n in e if op==233 and b>origin]
        r['prior_end_us']=round((max(b for op,a,b,n in e if op==233 and b<=t.seals[1])-origin)/84,3)
        a=[i for i,q in enumerate(e) if q[0]==225][-len(times)]
        commit=max(a for op,a,b,n in e if op==211)
        r['commit_us']=round((commit-origin)/84,3)
        output=[q for q in e if commit<=q[1]<t.seals[2]]
        r['io']={hex(op):[sum(1 for q in output if q[0]==op),round(sum(b-a for o,a,b,n in output if o==op)/84,2)] for op in {q[0] for q in output}}
        r['wire']=sum(q[4] for q in times)
        r['pre_e0']=sum(op==224 and b<t.seals[2] for op,_,b,_ in e[a:])
        tail=[(b,c) for op,b,c,_ in e if op==224 and b>=t.seals[2]]
        assert tail and tail[-1][0]>=t.until
        r['post_e0']=len(tail)
        r['post_e0_ms']=round(sum(c-b for b,c in tail)/84000,4)
        r['observe_us']=round((tail[-1][1]-t.until)/84,3)
        return r,times,t
    with patch.object(sink,'RTL',RTL),patch.object(prev,'Timestamp',Timed),patch.object(flow,'run',observed):
        row=prev.measure(fw,mode,seq,slots,d,ready,folder)
    events=[q.split() for q in (folder/'events').read_text().splitlines()]
    heads={v[3]:int(v[1]) for v in events if v[0]=='head' and v[-1]=='3'}
    ops=row['service']={}
    for v in events:
        if v[0]=='retire' and v[-1]=='3':
            op='.'.join(v[4:6])
            ops.setdefault(op,[]).append(round((int(v[1])-heads[v[3]])/21477.27,4))
    assert len(heads)==sum(map(len,ops.values()))
    row.update(detail(events))
    c=row['consumer']
    print(name,mode,pair,row['wire'],row['poll'],row['post_e0'],row['d2'],row['seal'],c['seal_head'],c['vb'],c['line'],c['ack_interval_ms'],ops.get('9.4'),flush=True)
    file.write_text(json.dumps(row,indent=2))
if __name__=='__main__':
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(run,product(sys.argv[1].split(','),sys.argv[2].split(','),sys.argv[3:])))
