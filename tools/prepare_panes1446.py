# SPDX-License-Identifier: MIT
"""Stabilize physical scroll positions before the first map offer."""
import shutil
from prepare_cart1446 import ARM,BASE,MODES,edit

PANES="""/* 1446. The collector may fold repeated rows or start a new map
 * halfway through a tile (even for a clipped 33rd cell). Keep the longest
 * run in its screen row, not after a singleton from a split. Build in
 * scratch and commit only a dense, bounded, independently drawable plan.
 * The lower pane then needs only its real fine scroll. */
static __attribute__((noinline)) unsigned panes1446(const struct nes_native165 *s,
 struct nes_native_video165 *p,uint8_t *first,uint8_t *end,uint8_t *bank,
 unsigned origin){
 unsigned anchor=p->hofs[0]&~7u;
 unsigned max=0,tail=32;
 uint8_t *a=p->hdma,*b=a+32;
 memset(b,0,32);
 for(unsigned y=0;y<224;){
  if(patched(s,y)){y++;continue;}
  unsigned fy=s->rows[y]&7,d=(y+((fy-y)&7))>>3;
  unsigned g=s->rows[y]>>3, e=epoch(s,y);
  unsigned z=y+1;
  for(;z<224 && z-y+fy<8;z++){
   if(patched(s,z) || (s->rows[z]&7)!=fy+z-y || epoch(s,z)!=e)break;
   unsigned other=s->rows[z]>>3;
   if(g==other)continue;
   const uint16_t *l=s->maps+33*g,*r=s->maps+33*other;
   if(((s->raster[z]>>30)&7) || different1393(l,r,64) || !tile(s,r[32]&16383,1))break;
  }
  if(d>=tail)return 0;
  if(d>=max)max=d+1;
  unsigned target=d;
  if(b[d]){
   if(max>=tail)return 0;
   --tail;
   if(z-y>(unsigned)(b[d]-a[d])){a[tail]=a[d];b[tail]=b[d];}
   else target=tail;
  }
  a[target]=y;b[target]=z;y=z;
 }
 for(unsigned i=0;i<max;i++)if(!b[i])return 0;
 unsigned n=max+32-tail;
 if(!n || (s->patch_count && n==32))return 0;
 for(unsigned i=0;i<n;i++){
  unsigned slot=i<max?i:i-max+tail;
  unsigned y=a[slot],z=b[slot];
  first[i]=y;end[i]=z;bank[i]=epoch(s,y);
  unsigned v=(8*(i+origin)+(s->rows[y]&7)-y-1)&1023;
  for(;y<z;y++){
   p->hofs[y]=anchor|((s->raster[y]>>30)&7);
   p->vofs[y]=v;
  }
 }
 return n;
}
"""

def prepare():
    for mode in MODES:
        dest=ARM/mode/'link'
        shutil.copytree(BASE/mode/'link',dest,dirs_exist_ok=True)
        src=dest/'src'
        if mode=='debug':
            for filename,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(src/filename,('1445','1446',n))
        edit(src/'nes_planner211.c',
            ('static bool build211(',PANES+'static bool build211('),
            (' unsigned gap1378=32;',""" bool anchored1446=false;
 if(!fixed1444 && !wave && !compact1158 && !s->counts[3] && !backdrop_used &&
    !solid1411 && groups && !patched(s,0)){
  /* Leave a continuous rolling window alone, including the column DMA path. */
  for(unsigned i=1;i<224;i++){
   if(p->vofs[i]==p->vofs[0] && !((p->hofs[i]^p->hofs[0])&~7u))continue;
   unsigned n=panes1446(s,p,first,end,bank,origin);
   memset(p->hdma,0,64); /* return borrowed bytes to the slot cache */
   if(n){groups=n;anchored1446=true;}
   break;
  }
 }
 unsigned gap1378=32;"""),
            ('gap1378=fixed1444?28:0;', 'gap1378=anchored1446?groups:fixed1444?28:0;'),
            ('if(!fixed1444)for(unsigned y=line+1;', 'if(!fixed1444 && !anchored1446)for(unsigned y=line+1;'),
            ('  p->hdma[at++]=(uint8_t)(n-y);',"""  /* Repeat a changed setting on the second scanline. If the
   * first HDMA write is missed it cannot shift a whole dialogue pane. */
  if(anchored1446 && y && n>y+1 &&
     (p->hofs[y-1]!=p->hofs[y] || p->vofs[y-1]!=p->vofs[y]))n=y+1;
  p->hdma[at++]=(uint8_t)(n-y);"""))
        for f in src.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare()
