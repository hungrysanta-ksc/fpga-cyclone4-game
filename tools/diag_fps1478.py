# SPDX-License-Identifier: MIT
"""V47 debug ABI. One largest map per second and longest gap per five seconds."""
from prepare_boards1311 import edit
import struct,sys,json
from pathlib import Path


def apply(src):
    # The table overlays the stopped runtime snapshot only for diagnostic V47.
    edit(src/'nes_runtime_board165.inc',
         ('  memcpy(buf+392,&native_runtime165,sizeof native_runtime165);',
          '  if(nes_board_id!=0xa2){memcpy(buf+392,&native_runtime165,sizeof native_runtime165);'),
         ('  memcpy(buf+747,nes_plan215.reply,20);','  memcpy(buf+747,nes_plan215.reply,20);}'),
         (' return nes_native165_bulk(native_io165,query,rx,page>255 ? 16 : sizeof query);',
          ' return native_io165 && nes_native165_bulk(native_io165,query,rx,page>255 ? 16 : sizeof query);'))
    # Use the general 60-second RUN log for DQ4 as well in this debug edition.
    edit(src/'nes_budget210.c',('movement_slot=(rom==0x9ac62bb9u && slot>=1 && slot<=4)?slot:0;','movement_slot=0;'))
    budget=src/'nes_budget210.c'
    b=budget.read_text()
    edit(budget,(b[b.index(' struct movement_log *m=movement;'):b.index('void nes_budget210_reset')], ' (void)interval1431;\n}\n'))
    edit(src/'nes_native_runtime165.c',
         ('  uint32_t committed950=nes_cost471_now();',"""
  uint32_t committed950=nes_cost471_now();
  unsigned hx=s->video->hofs[112],vy=s->video->vofs[112];"""),
         ('   if(capture1474)ptrcache[1862]=s->generation;',"""
   if(capture1474){
    ptrcache[1862]=s->generation;
    /* Full E0 identity checked. No new BEGIN before this read.
     * Direct page query is passive and never grants a credit. */
    unsigned second=nes_budget210.frame_start/100;
    if(second>59)second=59;
    uint32_t *m=ptrcache+392+6*second;
    unsigned rows=__builtin_popcountll(s->resident->map_upload);
    bool longest=slot<12 && peak[0]==now-prev && (uint16_t)peak[1]==s->frames;
    bool largest=rows>(m[0]>>24) || (rows==(m[0]>>24) && now-prev>m[1]);
    if(longest || largest){
     const struct nes_native_video165 *p=s->video;
     uint64_t d=p->map_dirty;
     uint32_t flags=__builtin_popcount((uint32_t)d & (uint32_t)(d>>32)) |
       ((p->hofs[112]-hx)&511u)<<6 | ((p->vofs[112]-vy)&1023u)<<15 |
       (unsigned)p->patch_count<<25 | (unsigned)p->map_inherit<<28;
     uint8_t rx[16]={0};
     uint32_t sample=0;
     if(page905(rx,256))memcpy(&sample,rx+1,4);
     if(largest){
      m[0]=s->frames | __builtin_popcountll(d)<<16 | rows<<24;
      m[1]=now-prev;m[2]=now-ptrcache[1859];m[3]=sample;
      m[4]=flags;m[5]=ptrcache[1859]-cost_mark471;
     }
     if(longest){
      uint32_t *w=ptrcache+1866+3*slot;
      w[0]=now-ptrcache[1859];w[1]=sample;w[2]=rows | (unsigned)__builtin_popcountll(d)<<8 | (flags&63)<<16;
     }
    }
   }"""))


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
    if (magic,edition)!=(0x3531425a,1478) or not dwt:raise ValueError('expected 1478 RUN')
    bins=[struct.unpack_from('<I',data,464+92*i)[0] for i in range(12)]
    if count!=sum(bins):raise ValueError('count')
    def mark(frame,gap,post,raw,rows,dirty,pairs):
        if not (0<frame<=count and 0<gap and post<=gap and pairs*2<=dirty<=rows<=64):
            raise ValueError('invalid V47 event')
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
                over500=struct.unpack_from('<I',data,7440)[0],bins=bins,largest_maps=maps,peaks=peaks)


if __name__=='__main__':
    for path in sys.argv[1:]:print(json.dumps(decode(Path(path).read_bytes()),indent=2))
