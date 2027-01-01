# SPDX-License-Identifier: MIT
"""V47/MN4/M36 debug ABI. One largest map per second and longest gap per five seconds."""
import struct,sys,json
from pathlib import Path


def counters(raw,post):
    # PA strobes and receiver STOP-port reads are hardware counts.
    # The time conversion for the wait loop is a replay-based proxy.
    if raw & 0xf000c000 != 0xd0008000:
        return dict(valid=False)
    dma=raw&16383
    checks=raw>>16&4095
    valid=dma!=16383 and checks!=4095
    return dict(valid=valid,dma_bytes=dma,port6001=checks,
                dma_payload_ms=round(dma*8/21477.272,4) if valid else None,
                poll_estimate_ms=round(checks*0.0285,4) if valid else None,
                post_seal_ms=round(post/84000,4))


def decode(data):
    if len(data)!=7616:raise ValueError('length')
    magic,edition,count,last,dwt,failed,partial,generation=struct.unpack_from('<8I',data)
    if magic!=0x3531425a or edition not in (1480,1481) or not dwt:raise ValueError('expected 1480 or 1481 RUN')
    bins=[struct.unpack_from('<I',data,464+92*i)[0] for i in range(12)]
    if count!=sum(bins):raise ValueError('count')
    production=[]
    for i in range(12):
        row=struct.unpack_from('<23I',data,464+92*i)
        tiles,size,reuse,obj=row[11:15]
        if obj>tiles or size!=16*(tiles+obj):raise ValueError('bad tile totals')
        production.append(dict(start_s=i*5,tiles_16B=tiles-obj,obj_32B=obj,bytes=size,hits=reuse))
    def mark(frame,gap,post,raw,rows,dirty,pairs):
        if not (0<frame<=count and 0<gap and post<=gap and pairs*2<=dirty<=rows<=64):
            raise ValueError('invalid V47/MN4/M36 event')
        if frame<=2016 and ((struct.unpack_from('<H',data,3006+frame*2)[0]-(gap>>11))&65535)>1:
            raise ValueError('ACK ring')
        return dict(frame=frame,gap_ms=round(gap/84000,4),rows=rows,dirty=dirty,
                    stale_only=rows-dirty,paired= pairs,post_ms=round(post/84000,4),
                    receiver=counters(raw,post))
    maps=[]
    peaks=[]
    for i in range(60):
        h,gap,post,raw,f,before=struct.unpack_from('<6I',data,1568+24*i)
        if not h:continue
        if before+post>gap:raise ValueError('bad SEAL endpoints')
        maps.append(dict(mark(h&65535,gap,post,raw,h>>24,h>>16&255,f&63),
            second=i,seal_prepare_ms=round(before/84000,4),inherit=bool(f>>28&1),
            dx=(((f>>6)+256)&511)-256,dy=(((f>>15)+512)&1023)-512,patch=f>>25&7))
    for i,num in enumerate(bins):
        if not num:continue
        gap,h,a,b,c,first,end,prev=struct.unpack_from('<5IiiI',data,7040+32*i)
        post,raw,info=struct.unpack_from('<3I',data,7464+12*i)
        if not sum(bins[:i])<(h&65535)<=sum(bins[:i+1]) or gap!=a+b+c or post>c:
            raise ValueError('bad peak')
        peaks.append(dict(mark(h&65535,gap,post,raw,info&255,info>>8&255,info>>16),
            start_s=5*i,to_commit_ms=round(a/84000,4),planner_ms=round(b/84000,4),
            seal_prepare_ms=round((c-post)/84000,4),generation=h>>16,previous=prev&65535,rejects=prev>>16))
    # One sample per second, not frequencies over all frames.
    for m in maps:
        m['dominant_evidence']=(
            'fresh_map' if not m['inherit'] else
            'destination_history' if m['stale_only']>m['dirty'] else
            'two_pages' if m['paired']*2>m['dirty']//2 else
            'patch' if m['patch'] else
            'scroll' if m['dx'] or m['dy'] else 'other')
    return dict(edition=edition,frames=count,last_ack_ms=last*10,failed=failed,partial=partial,
                over500=struct.unpack_from('<I',data,7440)[0],bins=bins,production=production,largest_maps=maps,peaks=peaks)


if __name__=='__main__':
    for path in sys.argv[1:]:print(json.dumps(decode(Path(path).read_bytes()),indent=2))
