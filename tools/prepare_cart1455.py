# SPDX-License-Identifier: MIT
"""Enforce the E9 record limit on both normal and early tile dispatch."""
from shutil import copytree
from prepare_boards1311 import edit
from prepare_cart1454 import ARM as BASE, LONG as OLD_LONG, OUT as PRIOR, MODES, GAMES, rom

OUT=PRIOR.parent/'nes-window1455'
ARM=OUT/'candidate'
LONG=OUT/'long'


def bounded(src):
    plan=src/'nes_plan_service200.c'
    text=plan.read_text()
    assert text.count('static bool flush(struct nes_plan200 *p){')==1
    text=text.replace('static bool flush(struct nes_plan200 *p){','''static bool flush_one1455(struct nes_plan200 *p){
 if(p->count>16 || p->bytes>240)return fail(p,1);''')
    a=text.index('static bool append(struct nes_plan200')
    b=text.index(' if(p->count>=15){',a)
    c=text.index(' if(p->bytes+n>240',b)
    assert text[b:c].count('memmove(records,records+cut,keep*step)')==1
    # Local sort windows can be longer than the FPGA's 16-record limit.
    # Share the split, including the saved bytes clobbered by the CRC and
    # in-place receive. The wire buffer never owns any of the retained tail.
    text=text[:a]+'''static bool prefix1455(struct nes_plan200 *p){
 unsigned step=p->obj_start?7:8;
 unsigned keep=p->count-15,cut=15*step-(p->buffer[4]==0x82?4:0);
 /* A deferred descriptor (2) still needs its normal E8 identity check.
  * An odd state is a two-record speculative poll, never a long batch. */
 if(keep>14 || p->bytes!=cut+keep*step || p->ending || (p->split1282&1))
  return fail(p,1);
 uint8_t *records=p->buffer+4;
 uint8_t saved[4];
 memcpy(saved,records+cut,4);
 p->count=15;p->bytes=cut;
 if(!flush_one1455(p))return false;
 memcpy(records+cut,saved,4);
 memmove(records,records+cut,keep*step);
 p->count=keep;p->bytes=keep*step;
 if(step==7)p->obj_start=p->bytes;
 return true;
}
static bool flush(struct nes_plan200 *p){
 /* A map callback may force the very first E9 before OBJ or END.
  * Split the same sorted prefix as append, then reacquire E8 credit. */
 if(p->count>16 && !prefix1455(p))return false;
 return flush_one1455(p);
}
'''+text[a:b]+''' if(p->count>=15 && (p->count==29 || encoded[0]!=(p->obj_start?0x80:0x81)) &&
    !prefix1455(p))return false;
'''+text[c:]
    plan.write_bytes(text.encode())


def align(src):
    # Non-linear rows can still be placed in screen order. Normalize X
    # before any map word is emitted. Keep both source planes exact.
    edit(src/'nes_planner211.c',
         (' bool anchored1446=false;', """ unsigned bridge1455=32;
 bool fixed_x1455=false;
 if(s->counts[3]>1 && !wave && !compact1158 && !s->patch_count &&
    !backdrop_used && !fixed1444 && !regular1433 && groups && p->hofs[0]==p->hofs[223]){
  unsigned edges=0,x=0;
  for(unsigned i=0;i<224;i++){
   x|=p->hofs[i];
   if(i && p->vofs[i]!=p->vofs[i-1])edges++;
  }
  /* A pane with per-cell exceptions cannot use the ordinary row
   * anchor. Its map is still produced one whole group at a time.
   * At integral X, write all 32 visible cells to the left page,
   * including cell zero. The clipped 33rd cell remains validated.
   * Keep the original mixed-plane tags and the exact fine Y. */
  if(!(x&7) && edges>=2 && edges<=4){
   memset(p->hofs,0,sizeof p->hofs);
   fixed_x1455=true;
   /* A repeated fine row between otherwise identical map groups can
    * carry different pattern planes. Keep distinct destinations. Move
    * the leading fragment into the unused top of the following tile,
    * remapping both planes. The new Y is live before the raster split.
    * One uniform row bounds the additional tile work. */
   for(unsigned i=1;i<groups;i++){
    unsigned a=first[i-1],b=first[i],z=end[i];
    if(b!=end[i-1] || b-a<3 || b-a>7 || z-a!=9 ||
       bank[i]!=bank[i-1] || p->vofs[a]==p->vofs[b])continue;
    unsigned pos=(s->rows[a]>>3)*33;
    unsigned t=0;
    while(t<33 && s->maps[pos+t]==s->maps[pos])t++;
    if(t!=33 || different1393(s->maps+pos,s->maps+(s->rows[b]>>3)*33,66))continue;
    for(t=a;t<z;t++)
     if(p->vofs[t]!=p->vofs[t<b?a:b] ||
        ((p->vofs[t]+t+1)&255)!=8*(t<b?i-1:i)+t-a-(t>=b))break;
    if(t!=z)continue;
    bridge1455=i;
    first[i]=end[i-1]=a+1;
    for(t=a+1;t<b;t++)p->vofs[t]=p->vofs[b];
    break;
   }
  }
 }
 bool anchored1446=false;"""),
         ('bool direct1275=groups && nes_project1275', 'bool direct1275=groups && bridge1455==32 && nes_project1275'),
         ('if(exceptional&1)exceptional=', 'if(g==bridge1455 || (exceptional&1))exceptional='),
         ('unsigned dest=fine(s,y,0,false);','unsigned dest=g==bridge1455?y-first[g]:fine(s,y,0,false);',2),
         ("  * Both new and old cases have at most five runs, each split into\n  * three single lines and chunks of at most 32 lines. */",
          """  * A fixed-X exceptional pane reasserts Y across its first tile
  * and every 16 lines afterwards. Keep every short run verbatim. */"""),
         ('p->vofs[y]))repeats=3;', 'p->vofs[y]))repeats=fixed_x1455?7:3;'),
         ('n-y<(returning1453?32u:127u)','n-y<(fixed_x1455?16u:returning1453?32u:127u)'))


def prepare(mode,long=False,aligned=True,early=True):
    assert not long or mode=='debug'
    link=(LONG if long else ARM)/mode/'link'
    copytree((OLD_LONG if long else BASE)/mode/'link',link,dirs_exist_ok=True)
    src=link/'src'
    bounded(src)
    if aligned:align(src)
    if not early:
        # A/B control only. Keep exactly the same X and repeat policy.
        planner=src/'nes_planner211.c'
        text=planner.read_text()
        a=text.index('   /* A repeated fine row between otherwise identical map groups')
        b=text.index('\n  }\n }\n bool anchored1446=false;',a)
        planner.write_bytes((text[:a].rstrip()+text[b:]).encode())
    if mode=='debug':
        for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
            edit(src/name,('1454','1455',n))
        # Last submitted length and number before the shared DMA overwrites TX.
        edit(src/'nes_native_runtime165.c',(' bool ok=s->transfer(s->ctx,tx,rx,n);',
            ''' if(!movement_slot && opcode==0xe9 && n>=8)
  ptrcache[1903]=(uint32_t)tx[3]<<16 | n;
 bool ok=s->transfer(s->ctx,tx,rx,n);'''))
    for path in src.glob('nes_*.c'):path.touch()


if __name__=='__main__':
    import sys
    if sys.argv[1:]==['batches']:
        for mode in MODES:prepare(mode,aligned=False)
        prepare('debug',True,aligned=False)
    elif sys.argv[1:]==['hud']:
        ARM=OUT/'hud'
        for mode in MODES:prepare(mode,early=False)
    else:
        assert not sys.argv[1:]
        for mode in MODES:prepare(mode)
        prepare('debug',True)
