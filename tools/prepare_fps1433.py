# SPDX-License-Identifier: MIT
"""Isolate Y reuse, page alignment and early wrapped map service."""
import shutil
import sys
from prepare_fps1432 import ARM as BASE, OUT as PRIOR, MODES, edit

OUT=PRIOR.parent/'nes-window1433'
ARM=OUT/'shared'
NEW=(0x7d,0x80,0x85,0x86,0x8d,0x8f,0x9c,0xbf,0xc1)
M5U=(0x84,0xb5)
TRIALS=('rows','anchor','motion')
RETIRED=(0x9a,0xa5)
WAVE=(0xa2,0xb1,0xb2,0xb3)
ACTIVE=tuple(b for b in range(0x7c,0xc5) if b not in RETIRED)


def profiles(ids):
    return ' ||\n     '.join('nes_board_id=='+hex(b) for b in ids)


def align(src):
    edit(src/'nes_resident211.h',
         ('uint8_t prev1429,bias1429;', 'uint8_t prev1429,bias1429,prev_x1433,bias_x1433;'))
    edit(src/'nes_resident211.c',
         ('if(s->epoch!=epoch){','if(s->epoch!=epoch){\n  s->prev_x1433=s->bias_x1433=0;'))
    edit(src/'nes_planner211.c',('  for(unsigned i=0;i<224;i++)p->vofs[i]=(p->vofs[i]+8*origin)&1023;',
         '''  /* This is placement only. Shift all split origins equally. Re-anchor
   * only across a discontinuity. Keep the regular 63/0 seam continuous.
   * With M5U actors put the first 32 columns on page one, so a pan in
   * either direction exposes page zero first (the normal early sender). */
  unsigned shift=0;
  if('''+profiles(NEW+M5U)+'''){
   unsigned h=p->hofs[0]>>3;
   if(!resident->prev_x1433 || ((resident->prev_x1433-h+3u)&63u)>8u){
    unsigned start=(nes_board_id==0x84 || nes_board_id==0xb5) && s->counts[2]?32:0;
    resident->bias_x1433=(start-h)&63;
   }
   resident->prev_x1433=h+1;
   shift=resident->bias_x1433*8u;
  }
  for(unsigned i=0;i<224;i++){
   p->vofs[i]=(p->vofs[i]+8*origin)&1023;
   if(shift)p->hofs[i]=(p->hofs[i]+shift)&511u;
  }'''))


def lead(src):
    # Only the M5U consumer's unordered row coverage is qualified here.
    # A seam crossing prevents the old monotonic prefill. Reserve at most
    # two packets, leaving two queue entries for the next producer.
    edit(src/'nes_planner211.c',
         ('  if(resident->offer_map && origin+groups<=32 && g>=next_offer){',
          '''  if((nes_board_id==0x84 || nes_board_id==0xb5) &&
     resident->offer_map && origin+groups>32 && (g==3 || g==6) &&
     !s->counts[3] && !s->patch_count && !backdrop_used && !compact1158){
   extern bool wrapped1433(void *,unsigned);
   if(!wrapped1433(resident->ctx,(origin+g-3)&31))return fail(p,7);
  }
  if(resident->offer_map && origin+groups<=32 && g>=next_offer){'''))
    edit(src/'nes_native_sink165.c',
         ('uint16_t words[21*32];','uint64_t issued1433; /* replaces unused words in the existing sink */'),
         (' maps869.keep=0;\n memset(s,0,', ' maps869.keep=0;maps869.issued1433=0;\n memset(s,0,'),
         (' s->serial=r->serial;', ' maps869.issued1433=0;\n s->serial=r->serial;'),
         (' if(s->hold1287)mask&=', ' mask&=~maps869.issued1433;\n if(s->hold1287)mask&='),
         ('bool prefix1295(','''bool rows1433(struct nes_native_sink165 *s,struct nes_native_video165 *p,
             struct nes_resident211 *r,unsigned row){
 if(row>29 || s->serial<=2 || s->map_next || !s->plan || s->plan->bank_history!=2)return true;
 struct nes_plan200 *plan=s->plan;
 if(plan->bulk_valid || plan->bulk_pending || plan->sent || plan->split1282 ||
    !plan->window || (uint16_t)(plan->window->sent-plan->window->retired)>=2)return true;
 uint64_t bits=UINT64_C(7)<<row;
 uint64_t mask=p->map_dirty|r->map_stale[r->target];
 if((mask&bits)!=bits || (bits&maps869.issued1433))return true;
 /* Only these three finalized rows, never a stale row ahead of the writer.
  * Do not consume an extra receipt or alter either bank's stale mask. */
 if(!nes_plan200_valid(plan) || !packet(s,24,2,row*64,p->map+row*64,192))return false;
 maps869.issued1433|=bits;
 return true;
}
bool prefix1295('''))
    edit(src/'nes_native_runtime165.c',('bool right1295(','''bool wrapped1433(void *ctx,unsigned row){
 struct nes_native_runtime165 *s=ctx;
 extern bool rows1433(struct nes_native_sink165 *,struct nes_native_video165 *,struct nes_resident211 *,unsigned);
 return rows1433(&s->sink,s->video,s->resident,row);
}
bool right1295('''))


def extend(src):
    # Replace the study's board-specific trial by a shared geometry decision.
    # Bits 15..19 have wave semantics only on the four wave profiles.
    f=src/'nes_planner211.c'
    data=f.read_text()
    start=data.index(' if(('+profiles(NEW))
    end=data.index('  origin=(s->raster[0]',start)
    edit(f,(data[start:end],''' bool regular1433=(unsigned)(nes_board_id-0x7c)<73u &&
     nes_board_id!=0x9a && nes_board_id!=0xa5 &&
     !compact1158 && !s->counts[3] && !s->patch_count && !backdrop_used && !solid1411;
 if(regular1433 && wave){
  for(unsigned i=0;i<224;i++)
   if((s->raster[i]>>15)&31){regular1433=false;break;}
 }
 if(regular1433){
'''),('  if('+profiles(NEW+M5U)+'){',
       '''  /* The 24-row column client retains its existing X placement. */
  if(nes_board_id!=0x95){'''),
       ('resident->offer_map && origin+groups<=32 && g>=next_offer',
        'resident->offer_map && origin+groups<=32 && (!origin || nes_board_id!=0x95) && g>=next_offer'))
    # CHR RAM always has history 1. Authorization comes from dirty/stale
    # row coverage, never the pattern cache. Two displayed banks are required.
    edit(src/'nes_native_sink165.c',
         ('row>29 || s->serial<=2 || s->map_next || !s->plan || s->plan->bank_history!=2',
          'row>29 || s->serial<=2 || !s->displayed || s->map_next || !s->plan || !s->plan->bank_history'))


def folded(src):
    edit(src/'nes_planner211.c',
         ('  origin=(origin+resident->bias1429)&31;', '''  origin=(origin+resident->bias1429)&31;
  /* The object-free planner can fold identical adjacent map rows into
   * a single group, moving their boundary with HDMA alone. A coarse Y
   * step need not advance this packed layout. Preserve its coordinates. */
  if(!s->counts[2] && groups*8u<224u)origin=0;'''),
         ('    if(!(s->raster[first[g]] & (31u<<15))', '''    /* A page-aligned window can still be panning. Keep the X hint
     * and the corresponding map columns on the shared rolling path. */
    if((!regular1433 || nes_board_id==0x95) && !(s->raster[first[g]] & (31u<<15))'''))


def build(trial):
    if trial not in (*TRIALS,'whole','shared'):
        raise ValueError(trial)
    for mode in MODES:
        dst=OUT/trial/mode/'link'
        shutil.copytree(BASE/mode/'link',dst)
        src=dst/'src'
        if mode=='debug':
            for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(src/name,('1432','1433',n))
        edit(src/'nes_planner211.c',
             ('if((nes_board_id==0x84 || nes_board_id==0xb5 ||',
              'if(('+profiles(NEW)+' ||\n     nes_board_id==0x84 || nes_board_id==0xb5 ||'))
        if trial!='rows':
            align(src)
        if trial in ('motion','whole','shared'):
            lead(src)
        if trial in ('whole','shared'):
            extend(src)
        if trial=='shared':
            folded(src)
        for f in src.glob('nes_*.c'):
            f.touch()


if __name__=='__main__':
    for name in sys.argv[1:]:
        build(name)
