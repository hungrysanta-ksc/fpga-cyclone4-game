# SPDX-License-Identifier: MIT
"""Apply recorded final receipts to the same linked ARM timeline once.
Only the final barrier is re-timed. Credit returns before SEAL remain modeled.
"""
from replay_fps1400 import OUT,BASE,LAST,timing_phase,prev,scene,flow,patch,json,sys,ProcessPoolExecutor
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
    for key in ('seal','output','d2','first'):assert check[key]==row[key],key
    edges=[(a,b) for op,a,b,_ in t.edges if op==224 and a>=t.seals[2]]
    assert edges[-1][0]>=t.until and all(a<t.until for a,b in edges[:-1])
    actual=dict(e0=len(edges),wire_ms=round(sum(b-a for a,b in edges)/84000,4),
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
    from package_fps1400 import pairs
    standard={k.replace('/','-') for k in pairs}
    with ProcessPoolExecutor(2) as pool:
        list(pool.map(job,[p for p in (OUT/'timing').glob('*/*/row.json')
                           if p.parents[1].name in sys.argv[1:] and p.parent.name.rsplit('-',1)[0] in standard and (not '--middle' in sys.argv or p.parent.name.split('-')[0] in {'1825','1827','1862','2110','2319'}) and not (p.parent.name.startswith('1646-') and not p.parent.name.endswith('-dirty')) and (not p.with_name('receipt.json').exists() or 'queue' not in json.loads(p.with_name('receipt.json').read_bytes()))]))
