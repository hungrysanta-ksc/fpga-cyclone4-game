# SPDX-License-Identifier: MIT
"""Replay linked E1 packets into the shipping 65816. Delays are a sensitivity test."""
from prepare_fps1378 import BASE,OUT,TREE
from pace_fps1374 import make,schedule,paced,cpu
from unittest.mock import patch
import sys,json
SCENES={'ordinary':['u2970','u2985','u3000'],'boundary':['u2970','u3000','u2985']}
sink=OUT.parent/'nes-window1377/fit01'/TREE/'sink-program.hex'
assert sink.read_bytes()==(cpu.RTL/cpu.TREE/'sink-program.hex').read_bytes()
original=cpu.instrument
def watch(script):
    s=original(script)
    return s.replace('return assert(p(a-0x400000))','''if generation==2 and p(0)==3 and a==0x400000+#packet-1 then event("descriptor") end
 return assert(p(a-0x400000))''')+"""
local count,port,src=0,0,0
cb(w,0x420b,0x420b,function(a,v)
 if generation~=2 or v~=1 then return end
 port=dma[0x4301]
 if port~=24 and port~=34 and port~=4 then return end
 assert(count==0)
 count=dma[0x4305]+dma[0x4306]*256
 src=(dma[0x4302]+dma[0x4303]*256)%32768
 event("start",port,count,src)
end)
cb(w,0x2100,0x2122,function(a,v)
 if a==0x2107 then event("publish",v) end
 if count>0 and (a==0x2118 or a==0x2119 or a==0x2122 or a==0x2104) then
  count=count-1
  if count==0 then event("enddma",port) end
 end
end)
local sampled=false
local function beam()
 if not sampled and generation==2 and packet and p(0)==3 then sampled=true;event("beam") end
end
cb(r,0x4212,0x4212,beam)
cb(r,0x2137,0x2137,beam)
"""
def measure(fw,folder,seq,delay,plan):
    with patch.object(cpu,'instrument',watch):
        v=paced(fw,folder,seq,delay,plan)
    events=[q.split() for q in (folder/'events').read_text().splitlines()]
    start=next(int(q[1]) for q in events if q[0]=='final' and q[3]=='2')
    prev=max(int(q[1]) for q in events if q[0]=='publish' and int(q[1])<start)
    ev=[(q[0],*map(int,q[1:])) for q in events if int(q[1])>start]
    def mark(what):return next(q for q in ev if q[0]==what)
    hd=next(q[1] for q in ev if q[0]=='head' and q[4]==3)
    d=[q for q in ev if q[0]=='start']
    end=[q for q in ev if q[0]=='enddma']
    assert len(d)==len(end) and [q[3] for q in d]==[q[3] for q in end]
    pub=next(q for q in ev if q[0]=='publish' and q[1]>end[-1][1])
    ack=mark('final')[1]
    assert hd<pub[1]<ack and end[-1][1]<pub[1]
    ms=lambda ticks:round(ticks/21477.27,4)
    def at(q):return ms(q-start)
    v.update(vb=round((pub[1]-prev)/357366),line=pub[2],seal_head=at(hd),
        seal_last_read=[at(q[1]) for q in ev if q[0]=='descriptor'],
        beam=[at(q[1]) for q in ev if q[0]=='beam'],
        first_dma=at(d[0][1]),last_dma_end=at(end[-1][1]),pub=at(pub[1]),
        pub_to_ack=ms(ack-pub[1]),active_dma=ms(sum(b[1]-a[1] for a,b in zip(d,end))),
        preseal=sum(q[4] for q in d if q[1]<hd),
        final_dma_start=at(next(q[1] for q in d if pub[1]-q[1]<60000)),
        dma=[(at(q[1]),at(z[1]),*q[2:]) for q,z in zip(d,end)])
    return v

def main(root,which,delays):
    result={}
    seq=make(SCENES[which],[255,0,0])
    for tag,fw in [('before',BASE),('after',root)]:
        plan,cost=schedule(fw,seq,2)
        result[tag]=dict(bus=cost,delays={})
        for delay in delays:
            folder=root/'pace'/which/tag/str(delay)
            v=measure(fw,folder,seq,delay,plan)
            result[tag]['delays'][delay]=v
            print(which,tag,delay,v['vb'],v['line'],v['seal_head'],v['beam'],v['pub'],v['preseal'],flush=True)
            (root/(which+'.json')).write_text(json.dumps(result,indent=2))
if __name__=='__main__':main(OUT/sys.argv[1],sys.argv[2],list(map(int,sys.argv[3:])))
