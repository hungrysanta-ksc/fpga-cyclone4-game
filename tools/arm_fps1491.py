# SPDX-License-Identifier: MIT
"""1491. Retain exact CHR hits, clip map submissions to both ACKed generations."""
from arm_fps1490 import OUT as PRIOR,edit,copytree,copyfile,patch,review
import sys
OUT=PRIOR.parent/'nes-window1491'

def prepare(trial='fixed'):
    assert trial in ('map','fixed','cache','obj','trim')
    dst=OUT/trial
    for mode in ('release','debug'):
        if trial!='fixed' and mode=='debug':continue
        src=dst/mode/'link/src'
        prior=PRIOR/'fixed'/mode/'link'
        if not src.exists():copytree(prior,src.parent)
        for name in ('nes_checkpoint112.c','nes_runtime_board165.inc','nes_planner211.c','nes_native_sink165.c','nes_resident211.c','nes_resident211.h'):
            copyfile(prior/'src'/name,src/name)
        if mode=='debug':
            edit(src/'nes_checkpoint112.c',('1490','1491',2))
            edit(src/'nes_runtime_board165.inc',('buf[1]=1490;', 'buf[1]=1491;'))
            (src/'nes_h1_stm32.c').touch()
        plan=src/'nes_planner211.c'
        sink=src/'nes_native_sink165.c'
        resident=src/'nes_resident211.c'
        header=src/'nes_resident211.h'
        rule=next(x for x in header.read_text().splitlines() if x.startswith('#define LEFT1435 '))
        edit(header,(rule,"unsigned left1491(void);\n#define LEFT1435 left1491()"))
        edit(sink,('unsigned nes_wide1486(void){','__attribute__((noinline)) unsigned left1491(void){return '+rule.split(' ',2)[2]+';}\nunsigned nes_wide1486(void){'))
        if trial!='obj':
            edit(plan,('uint32_t nes_changes1278;',"""uint32_t nes_changes1278;
/* One live renderer. A bit records a changed 16-bit map word since
 * the last display. Keep the previous changes for the opposite bank. */
uint32_t cols1491[2][64];"""),
                 ('  memcpy(p->map+at,&value,sizeof value);',"""  memcpy(p->map+at,&value,sizeof value);
  cols1491[0][at>>6]|=1u<<((at>>1)&31);"""),
                 (' nes_changes1278=inherit?',""" memcpy(cols1491[1],cols1491[0],sizeof cols1491[0]);
 memset(cols1491[0],inherit?0:255,sizeof cols1491[0]);
 nes_changes1278=inherit?"""),
                 ('     memcpy(dest,src,64);','     cols1491[0][row1309]=UINT32_MAX;\n     memcpy(dest,src,64);'),
                 ('   memcpy(p->map+(a^2048),p->map+a,2);',"""   uint16_t mirror;
   memcpy(&mirror,p->map+a,2);
   map_word185(p,a^2048,mirror);"""))
            edit(sink,('  if(!packet(s,(early==1||early==3||adjacent)?24:2,2,first*64,p->map+first*64,count*64))',"""  /* Only trim the two ends of a checked run. Interior rows remain
   * contiguous, with the same number of packet credits and receipts. */
  extern uint32_t cols1491[2][64];
  unsigned at=first*64,n=count*64;
  uint32_t lo=cols1491[0][first]|cols1491[1][first];
  uint32_t hi=cols1491[0][g-1]|cols1491[1][g-1];
  if(s->serial>2 && lo && hi && nes_wide1486()){
   unsigned skip=2*__builtin_ctz(lo);
   at+=skip;n-=skip+2*__builtin_clz(hi);
  }
  if(!packet(s,(early==1||early==3||adjacent)?24:2,2,at,p->map+at,n))"""))
        if trial!='map':
            # No eviction is possible in sparse mode. Project all hits even
            # when a large CHR bank switch leaves more than 24 cold tags.
            edit(resident,("s->dirty_chr || ++holes>24","s->dirty_chr || (++holes>24 && !sparse)"))
        if trial in ('fixed',):
            # A single exception can drop the coarse-X bias for one frame.
            # Keep the previous aligned page when the raw origin hasn't moved.
            edit(plan,('if(fixed1444 || ((!regular1433', '''if(fixed1444 || (!regular1433 && !wave && groups<=32 && s->counts[3] &&
       !backdrop_used && !s->patch_count && resident->prev_x1433==1+(p->hofs[first[g]]>>3) &&
       !((resident->bias_x1433+(p->hofs[first[g]]>>3))&63)) || ((!regular1433'''))
        if trial in ('obj','fixed','trim'):
            # Each target rotates independently. Advance by 20 slots per
            # return to spread replacement across full contiguous runs.
            edit(resident,('0xa7?2:8','0xa7?2:10'))
            # Up to 60 literal sprites fit one DATA packet before the fill.
            edit(sink,('section==4?(count>192?192:count)','section==4?(count>240?240:count)'))
    copyfile(PRIOR/'fixed/selectors.json',dst/'selectors.json')

if __name__=='__main__':
    if len(sys.argv)==1:prepare()
    elif sys.argv[1]=='prepare':prepare(sys.argv[2])
    else:
        with patch.object(review,'OUT',OUT):review.check('fixed',sys.argv[1])
