# SPDX-License-Identifier: MIT
"""Common placement optimization for split scrolling backgrounds."""
from arm_fps1489 import OUT as PRIOR, edit, copytree, copyfile, patch, review
import sys
OUT=PRIOR.parent/'nes-window1490'

def prepare(trial='fixed'):
    assert trial in ('fifo','stable','fixed')
    dst=OUT/trial
    for mode in ('release','debug'):
        src=dst/mode/'link/src'
        prior=PRIOR/'fixed'/mode/'link'
        if not src.exists():copytree(prior,src.parent)
        for name in ('nes_checkpoint112.c','nes_runtime_board165.inc','nes_planner211.c'):
            copyfile(prior/'src'/name,src/name)
        if mode=='debug':
            edit(src/'nes_checkpoint112.c',('1489','1490',2))
            edit(src/'nes_runtime_board165.inc',('buf[1]=1489;', 'buf[1]=1490;'))
            (src/'nes_h1_stm32.c').touch()
        plan=src/'nes_planner211.c'
        edit(plan,("order[i]=order[--tail];","order[i]=order[extra1490++];"),
             ("  for(unsigned i=0;i<groups;i++)\n   if(i>=28", """  /* Keep earlier split rows in place when a new split near the
   * bottom appears. Consume the spill list in raster order. All indices
   * are resolved before the same scratch is reused below. */
  unsigned extra1490=32;
  for(unsigned i=0;i<groups;i++)
   if(i>=28"""))
        if trial in ('stable','fixed'):
            edit(plan,
             ('if(groups>=28 && !compact1158 && !regular1433', 'if(groups>=28 && groups<=32 && (!compact1158 || wave) && !regular1433'),
             ("""    for(unsigned y=first[j];y<end[j];y++)
     p->vofs[y]=(p->vofs[y]+8*(i-j))&1023;
   }""","""    order[128+j]=i;
   }
   /* The compact path can map several disjoint scanlines to one
    * physical row. Apply the inverse permutation to every normal
    * scanline, including aliases. No paired pages, raw or backdrop. */
   for(unsigned y=0;y<224;y++)if(!patched(s,y)){
    unsigned j=((p->vofs[y]+y+1)>>3)&31;
    p->vofs[y]=(p->vofs[y]+8*(order[128+j]-j))&1023;
   }"""),
             ('memset(order,0,128);','memset(order,0,160);\n  if(compact1158)goto keep1475;'))
        if trial=='fixed':
            edit(plan,('unsigned band=(first[i]+end[i]-1)>>4;', '''unsigned band=(first[i]+end[i]-1)>>4;
   /* Compaction may record only the first scanline, with the next
    * seven lines joining it through aliases. Use the centre of the
    * referenced tile, keeping the original band at both screen edges. */
   if(compact1158 && first[i]>=8 && first[i]<220)
    band=(first[i]+4-(s->rows[first[i]]&7))>>3;'''))
    copyfile(PRIOR/'fixed/selectors.json',dst/'selectors.json')

if __name__=='__main__':
    if len(sys.argv)==1:prepare()
    elif sys.argv[1]=='prepare':prepare(sys.argv[2])
    else:
        with patch.object(review,'OUT',OUT):review.check('fixed',sys.argv[1])
