# SPDX-License-Identifier: MIT
"""Keep stationary split panes in a single physical coordinate system."""
import shutil
from prepare_fps1443 import OUT as PRIOR,ARM as BASE,MODES,IDS,edit
OUT=PRIOR.parent/'nes-window1444'
ARM=OUT/'trial'

RULE="""/* A split line has its own composed pixels. Keep both ordinary
 * panes at the same SNES scroll, even if capture folded blank runs.
 * Validate before any row is offered. A tile may end with a composed
 * line, but no normal row may borrow another tile's fine Y or epoch. */
static bool fixed_panes1444(const struct nes_native165 *s){
 if(s->counts[3] || !s->patch_count)return false;
 for(unsigned y=0;y<224;y++){
  if(patched(s,y)){
   if((y&7)!=7)return false;
   continue;
  }
  if((s->raster[y]>>30)&7 || ((s->rows[y]^y)&7))return false;
  if((y&7) && (s->rows[y]!=s->rows[y-1]+1 || epoch(s,y)!=epoch(s,y-1)))return false;
 }
 return true;
}
"""

def prepare():
    for mode in MODES:
        dst=ARM/mode/'link'
        shutil.copytree(BASE/mode/'link',dst)
        src=dst/'src'
        if mode=='debug':
            for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(src/name,('1443','1444',n))
        edit(src/'nes_planner211.c',
             ('static bool build211(',RULE+'static bool build211('),
             ('retry1158:',""" const bool fixed1444=!wave && !backdrop_used && !solid1411 && fixed_panes1444(s);
retry1158:"""),
             ('  if(compact1158 && prior_fine<8',"""  if(fixed1444)split=(y&7)==0;
  if(compact1158 && prior_fine<8"""),
             ('  gap1378=0;',"""  /* A flat patch uses a spare row outside both visible panes. */
  gap1378=fixed1444?28:0;"""),
             ('  for(unsigned y=line+1;y<224;y++)p->vofs[y]', '  if(!fixed1444)for(unsigned y=line+1;y<224;y++)p->vofs[y]'),
             ('    if((!regular1433 || nes_board_id==0x95)', '    if(fixed1444 || ((!regular1433 || nes_board_id==0x95)'),
             ('&& !s->counts[3] && !s->patch_count)\n     memset(p->hofs','&& !s->counts[3] && !s->patch_count))\n     memset(p->hofs'))
        for f in src.glob('nes_*.c'):f.touch()

if __name__=='__main__':prepare()
