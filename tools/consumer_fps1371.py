# SPDX-License-Identifier: MIT
"""Third-page DMA after a controlled start delay. Unmodified 65816, queued ARM packets."""
from verify_fps1371 import *

def instrument(script):
    assert script.count('if generation==1 then ready=')==1
    script=script.replace('if generation==1 then ready=', 'if generation==2 then ready=')
    return script+"""
local dma={}
cb(w,0x4300,0x437f,function(a,v)dma[a]=v end)
cb(w,0x420b,0x420b,function(a,mask)
 if generation~=2 or not mask or mask==0 then return end
 for i=0,7 do
  if mask & (1<<i) ~=0 then
   local b=0x4300+i*16
   event("dma",dma[b+1] or -1,(dma[b+5] or 0)+256*(dma[b+6] or 0))
  end
 end
end)
"""
def measure(fw,folder,keys,delay):
    stats=run(fw,'debug',source(keys[:3]),layout(fw,'debug'),folder,delay,board=160,
              sink=RTL/TREE/'sink-program.hex',instrument=instrument)
    lines=[s.split() for s in (folder/'events').read_text().splitlines()]
    start=stats[1]['final']
    stop=stats[2]['final']
    first=next(int(p[1]) for p in lines if p[0]=='head' and int(p[1])>start)
    seal=next(int(p[1]) for p in lines if p[0]=='head' and p[4]=='3' and p[-1]=='3')
    dma=[list(map(int,s[1:])) for s in lines if s[0]=='dma']
    assert dma and all(first<=t<stop and b>0 for t,line,port,b in dma)
    def ms(t):return round(t/21477.27,4)
    return dict(first_to_seal_ms=ms(seal-first),seal_to_ack_ms=ms(stop-seal),ack_interval_ms=ms(stop-start),
                dma_bytes=sum(q[3] for q in dma),before_seal=sum(b for t,_,_,b in dma if t<seal),
                ports={str(port):sum(b for _,_,p,b in dma if p==port) for port in set(q[2] for q in dma)},
                dma_starts=len(dma),last_dma_line=dma[-1][1],last_ack_line=stats[-1]['line'])
if __name__=='__main__':
    root=OUT/sys.argv[1]
    report={}
    for key,frames in SEQS.items():
        for delay in (0,8000):
            folder=root/'delayed'/(key+str(delay))
            r=report[key+str(delay)]={tag:measure(fw,folder/tag,frames,delay) for tag,fw in [('before',BASE),('after',root)]}
            print(r,flush=True)
    (root/'dma.json').write_text(json.dumps(report,indent=2))
