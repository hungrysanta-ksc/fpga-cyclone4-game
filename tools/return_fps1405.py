# SPDX-License-Identifier: MIT
"""Apply recorded final receipts to the same linked ARM timeline once.
Only the final barrier is re-timed. Credit returns before SEAL remain modeled.
"""
from replay_fps1405 import OUT,PREVIOUS,BASE,LAST,timing_phase,prev,scene,flow,patch,json,sys,ProcessPoolExecutor
from verify_fps1371 import decode
from hashlib import sha256
def digest(trace, count=3):
    # Keep each generation separate. Compare the full request per
    # slot, never the packet count or an aggregate number of tiles.
    grouped=[]
    for tx in trace:
        if tx[0]==225 and tx[1]==1:grouped.append([])
        if tx[0]==233 or tx[0]==225:grouped[-1].append(tx)
    assert len(grouped)==count
    results=[]
    for i,stream in enumerate(grouped,1):
        slots=decode(stream)
        tiles=[]
        packets=[];words={}
        for tx in stream:
            if tx[0]!=225:continue
            assert int.from_bytes(tx[9:11],'little')==i
            if tx[1]==7:
                unit=32 if tx[2] else 16
                at=int.from_bytes(tx[11:13],'little')
                size=int.from_bytes(tx[15:17],'little')
                assert size and at%unit==size%unit==0
                tiles.extend((tx[2],x//unit) for x in range(at,at+size,unit))
            elif tx[1] in (2,4,5,8):
                # Compare the independently expanded address set. The
                # palette may be three or four packets after interleaving.
                start=int.from_bytes(tx[11:13],'little')
                unit=bytes(tx[17:-2])
                assert len(unit)==int.from_bytes(tx[13:15],'little')
                size=int.from_bytes(tx[15:17],'little')
                if tx[1]!=2:
                    assert len(unit)==(4 if tx[1]==8 else 2) and size and not size%len(unit)
                    unit=unit*(size//len(unit))
                else:assert not size
                for a,v in enumerate(unit,start):
                    assert (tx[2],a) not in words
                    words[tx[2],a]=v
            else:packets.append(bytes(tx[1:3]+tx[5:-2]))
        assert sorted(tiles)==sorted(slots)
        results.append(sha256(repr((sorted(slots.items()),sorted(packets),sorted(words.items()))).encode()).hexdigest())
    return results

def job(path):
    name=path.parents[1].name
    end,ready,mode=path.parent.name.removesuffix('-dirty').rsplit('-',2)
    fw=BASE if name=='base' else OUT/name
    row=json.loads(path.read_bytes())
    deadline=round(84000*row['consumer']['ack_interval_ms'])
    class Feedback(prev.Timestamp):
        def transfer(self,u,pc,size,user):
            dest=u.reg_read(flow.REGS[2])
            command=bytes(u.mem_read(u.reg_read(flow.REGS[1]),2))
            super().transfer(u,pc,size,user)
            if command[0]==225:self.head=command[1]
            if command[0]==224:
                if not hasattr(self,'probes'):self.probes=[]
                rx=bytes(u.mem_read(dest,20))
                assert rx[1]==247
                used=(int.from_bytes(rx[3:5],'big')-int.from_bytes(rx[5:7],'big'))&65535
                assert used<=4
                self.probes.append((self.spi_start,getattr(self,'head',0)==3 and used<=1))
            if len(self.seals)==3 and self.now==self.seals[2]:
                self.until=self.seals[1]+self.lag*84+deadline
                assert self.until>self.now
    seq,slots,d=scene(int(end))
    with patch.object(flow,'Track',Feedback),patch.object(flow,'ClockPeer',prev.Probe):
        check,_,t=flow.run(fw,mode,seq,*timing_phase(int(ready)),slots,d)
    checked=digest(t.trace)
    base_folder=OUT.parent/'nes-window1404/timing/phase'
    if not (base_folder/path.parent.name/'row.json').exists():
        # For every additional phase run 1404 directly for semantic equivalence.
        prior={'tile_order':None,'payloads':None}
    else:
        prior=json.loads((base_folder/path.parent.name/'row.json').read_bytes())
    if (row['tile_order'],row['payloads'])!=(prior['tile_order'],prior['payloads']):
        with patch.object(flow,'Track',prev.Timestamp),patch.object(flow,'ClockPeer',prev.Probe):
            _,_,base=flow.run(PREVIOUS,mode,seq,*timing_phase(int(ready)),slots,d)
        assert digest(base.trace)==checked

    for key in ('seal','output','d2','first'):assert check[key]==row[key],key
    edges=[(a,b) for op,a,b,_ in t.edges if op==224 and a>=t.seals[2]]
    assert edges[-1][0]>=t.until and all(a<t.until for a,b in edges[:-1])
    actual=dict(semantic_baseline=True,semantic=checked,e0=len(edges),wire_ms=round(sum(b-a for a,b in edges)/84000,4),
                hold_ms=round((t.until-t.seals[2])/84000,4),
                observe_us=round((edges[-1][0]-t.until)/84,3))
    boundary=max(a for op,a,b,_ in t.edges if op==211)
    probes=[final for begin,final in t.probes if begin>=boundary]
    actual.update(queue=len(probes)-sum(probes),display=sum(probes))
    if name!='base':
        import struct
        bins=struct.unpack('<276I',t.uc.mem_read(t.symbols['nes_budget210']+4,1104))
        assert sum(bins[15::23])==sum(v for _,v in t.probes)
        assert sum(bins[8::23])==20*len(t.probes)
    print(name,path.parent.name,actual,flush=True)
    path.with_name('receipt.json').write_text(json.dumps(actual,indent=2))
if __name__=='__main__':
    from package_fps1405 import pairs,edge,sweep
    from test_fps1403 import LATE
    standard={k.replace('/','-') for k in pairs+edge+sweep}|{f'{i}-26000' for i in LATE}|{'3339-30000'}
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(job,[p for p in (OUT/'timing').glob('*/*/row.json')
                           if p.parents[1].name in sys.argv[1:] and p.parent.name.rsplit('-',1)[0] in standard and (not '--middle' in sys.argv or p.parent.name.split('-')[0] in {'1825','1827','1862','2110','2319'}) and not (p.parent.name.startswith('1646-') and not p.parent.name.endswith('-dirty')) and (not p.with_name('receipt.json').exists() or 'semantic_baseline' not in json.loads(p.with_name('receipt.json').read_bytes()))]))
