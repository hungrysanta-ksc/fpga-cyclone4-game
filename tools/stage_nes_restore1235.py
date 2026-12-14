# SPDX-License-Identifier: MIT
"""Faster validated geometry expansion in the direct receiver."""
import sys
from pathlib import Path
from stage_nes_offer1234 import stage as prior,run,once


def stage(src,out):
    prior(src,out)
    s=out.read_text()
    # Only bits 12..14 advance inside a fine-Y group. Cross the boundary
    # with the original nametable logic (including coarse Y 29 and 31).
    s=once(s,""" for(unsigned i=1;i<count;i++){
  first=raster_next471(first);
  s->raster[start+i]=first;
 }""",""" uint64_t *dst=s->raster+start+1;
 unsigned left=count-1;
 while(left){
  first=raster_next471(first);
  uint32_t lo=(uint32_t)first,hi=(uint32_t)(first>>32);
  unsigned n=8u-((lo>>12)&7u);
  if(n>left)n=left;
  left-=n;
  if(n==8){
   uint64_t v=first;
   dst[0]=v;dst[1]=v+4096;dst[2]=v+8192;dst[3]=v+12288;
   dst[4]=v+16384;dst[5]=v+20480;dst[6]=v+24576;dst[7]=v+28672;
   dst+=8;first=v+28672;continue;
  }
  do{
   *dst++=((uint64_t)hi<<32)|lo;
   lo+=0x1000;
  }while(--n);
  first=((uint64_t)hi<<32)|(lo-0x1000);
 }""")
    # All 224 rows must still participate in the independent slot check.
    s=once(s,"""  for(unsigned y=0;y<224;y++)if((s->raster[y]>>49)&1){
   if(((s->raster[y]>>50)&7)!=slot++)return fail(s,31);
  }""","""  for(unsigned y=0;y<224;y+=4){
   const uint64_t *r=s->raster+y;
   if(((r[0]|r[1]|r[2]|r[3])>>49)&1){
    for(unsigned j=0;j<4;j++)if((r[j]>>49)&1){
     if(((r[j]>>50)&7)!=slot++)return fail(s,31);
    }
   }
  }""")
    # Full groups only. Reuse the checked first element for the state
    # transition. Keep the general decoder for short groups and repeats.
    marker="  unsigned width=(kind==0&&(index&0x1000))?8:widths[kind];"
    s=once(s,marker,"""  if((tag==0xf907 || tag==0xfd07) && n-pos>=8 &&
     s->state==NES_NATIVE165_RECEIVING && s->counts[1] && gen==s->generation){
   unsigned k=(index>>8)&7,start=s->at[k];
   if(start+8>s->counts[k] || s->next_kind==7)return fail(s,33);
   unsigned bound=k==5?64u:8u*(s->counts[0]?s->counts[0]/33u:s->last_tile);
   const uint8_t *v=p+pos;
   if(!logical_record(s,k,gen,start,v[0]))return false;
   for(unsigned i=1;i<8;i++)if(v[i]>=bound)return fail(s,k==1?10:9);
   memcpy((k==1?s->rows:s->palette)+start,v,8);
   s->at[k]+=7;s->records+=7;pos+=8;
   uint64_t group;
   memcpy(&group,v,8);
   nes_trace166_record(s,kind,gen,index,__builtin_bswap64(group));
   continue;
  }
  if(kind==2 && !s->wide && s->state==NES_NATIVE165_RECEIVING &&
     s->next_kind==2 && s->counts[1] && gen==s->generation &&
     index==s->at[2] && index<s->counts[2] && n-pos>=7){
   if(p[pos]>=4)return fail(s,9);
   uint32_t hi,lo;
   memcpy(&hi,p+pos-1,4);
   memcpy(&lo,p+pos+3,4);
   uint64_t v=((uint64_t)(__builtin_bswap32(hi)&0xffffffu)<<32)|__builtin_bswap32(lo);
   s->objects[index]=v;s->at[2]++;s->records++;pos+=7;
   nes_trace166_record(s,kind,gen,index,v);
   continue;
  }
"""+marker)
    out.write_text(s)


if __name__=="__main__":
    run(Path(sys.argv[1]),receiver_stage=stage)
