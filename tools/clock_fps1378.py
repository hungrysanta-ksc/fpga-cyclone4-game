# SPDX-License-Identifier: MIT
"""Charge Cortex-M4 instruction and SPI budgets in chronological 3-capture trials."""
from pace_fps1378 import measure,BASE,OUT,cpu
from pace_fps1374 import Bus,Counter,layout,REGS,driver
import verify_fps1373 as ref
from unittest.mock import patch
import json,sys

part=ref.part
def source(key):
    folder=OUT/'sample/wide1'
    if (folder/('replay-1117-'+key+'-vsim.log')).is_file():
        return ref.fields(key,OUT=folder,edition=1117)
    return part(key)

class Clock(Bus):
    unmetered=False
    def transfer(self,u,pc,size,user):
        n=u.reg_read(REGS[3])
        super().transfer(u,pc,size,user)
        if len(self.e1)!=len(self.counts):
            self.counts.append((self.total+self.insns,n))

def packet_times(fw,seq,mode):
    t=Clock(fw,mode,layout(fw,mode))
    t.change=driver(fw,mode,225,211)/84-31.3
    t.e1=[];t.us=0;t.lag=2;t.after=-1;t.count=Counter();t.first={};t.counts=[]
    t.restart(seq)
    for i in range(1,4):
        pos=len(t.e1)
        t.e9=[];t.tile=[]
        assert t.play_frame(i) and t.peer.active_gen==i
    rows=[]
    for (i,at,kind),(count,n) in zip(t.e1[pos:],t.counts[pos:],strict=True):
        rows.append((i,at-t.e1[pos][1],kind,count-t.counts[pos][0],n))
    assert rows[0][2]==1 and rows[-1][2]==3
    return rows,t.change+31.3

def timed(fw,seq,folder,rows,overhead,cpi,offset,mode):
    plan=[(j,round((at+cpi*ins/84)*21.47727),kind) for j,at,kind,ins,n in rows]
    payload=','.join(f'[{j}]={round((overhead+8*n/5.25)*21.47727)}' for j,at,k,ins,n in rows)
    # When a full queue defers an E1, also defer the rest of its SPI
    # schedule. A returned credit needs both E0 and the current E1.
    run=cpu.run
    def replay(fw,unused,*args,instrument,**kw):
        def hook(s):
            s=instrument(s)
            old='if prior then due=math.max(due,assert(returned[prior])+1342) end'
            assert s.count(old)==1
            s='local postponed=0;local payload={'+payload+'}\n'+s
            return s.replace(old,"""due=due+postponed
      if prior then
        local extra=math.max(0,assert(returned[prior])+ROUNDTRIP+payload[j]-due)
        postponed=postponed+extra
        due=due+extra
      end""".replace('ROUNDTRIP',str(round((overhead+160/5.25)*21.47727))))
        return run(fw,mode,*args,instrument=hook,**kw)
    with patch.object(cpu,'run',replay),patch.object(cpu,'layout',lambda a,b:layout(a,mode)):
        return measure(fw,folder,seq,offset,plan)

def main(root,first,offsets):
    keys=['u'+str(i) for i in (first,first+15,first+30)]
    with patch.object(ref,'part',source):
        masks=[255]+[sum(0x11<<j for j in range(4) if ref.pattern(x)[1024*j:1024*j+1024]!=ref.pattern(y)[1024*j:1024*j+1024]) for x,y in zip(keys,keys[1:])]
        seq=ref.make(keys,masks)
    report=dict(frames=keys,dirty=masks)
    name='seq'+str(first)
    for tag,fw in [('before',BASE),('after',root)]:
        for mode in ('debug','release'):
            rows,overhead=packet_times(fw,seq,mode)
            results={}
            report[tag+mode]=dict(packet_count=len(rows),wire_ms=rows[-1][1]/1000,instructions=rows[-1][3],overhead_us=overhead,results=results)
            for cpi in (2,3):
                for delay in offsets:
                    key=f'{cpi}-{delay}'
                    folder=root/name/tag/mode/key
                    r=results[key]=timed(fw,seq,folder,rows,overhead,cpi,delay,mode)
                    print(name,tag,mode,key,r['vb'],r['line'],r['seal_head'],r['ack_interval_ms'],flush=True)
            (root/(name+'.json')).write_text(json.dumps(report,indent=2))
if __name__=='__main__':main(OUT/sys.argv[1],int(sys.argv[2]),list(map(int,sys.argv[3:])))
