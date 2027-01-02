# SPDX-License-Identifier: MIT
"""Common ARM planner. Preserve the restricted 1487 debug manifest."""
from arm_fps1487 import OUT as DIAG, PRIOR, copytree, copyfile, edit
from arm_fps1486 import review, patch
import sys

OUT=DIAG.parent/'nes-window1488'

def prepare(trial='fixed',stride=8):
    dst=OUT/trial
    for mode,base in [('release',PRIOR),('debug',DIAG)]:
        src=dst/mode/'link/src'
        prior=base/'fixed'/mode/'link'
        if not src.exists():copytree(prior,src.parent)
        for file in ('nes_planner211.c','nes_resident211.c','nes_checkpoint112.c','nes_runtime_board165.inc'):
            copyfile(prior/'src'/file,src/file)
        if mode=='debug':
            edit(src/'nes_checkpoint112.c',('1487','1488',2))
            edit(src/'nes_runtime_board165.inc',('buf[1]=1487;', 'buf[1]=1488;'))
            (src/'nes_h1_stm32.c').touch()
        edit(src/'nes_planner211.c',
             ('bool all_obj1412=palettes==1 && !s->patch_count;', '''/* A raw or OBJ-disabled scanline only prevents the fast path
  * in its own band. A full 8x8 sprite can touch at most two bands.
  * Split palettes and re-anchored panes keep the per-line checks. */
 unsigned slow1488=palettes==1?0u:~0u;'''),
             ('if(!(hi1393&256u))all_obj1412=false;', 'if(!(hi1393&256u))slow1488|=1u<<(y>>3);'),
             ('next_offer=3;all_obj1412=false;', 'next_offer=3;slow1488=~0u;'),
             ('bool dense1412=all_obj1412 && mask==255 && (unsigned)top<=216;',
              '''bool dense1412=mask==255 && (unsigned)top<=216 && !(slow1488&(3u<<(top>>3)));'''))
        if stride!=4:
            edit(src/'nes_resident211.c',('((nes_board_id==0xa7?2:4)*s->serial+s->next_obj1295+i)&127',
                 '((nes_board_id==0xa7?2:%d)*s->serial+s->next_obj1295+i)&127'%stride))
    copyfile(PRIOR/'fixed/selectors.json',dst/'selectors.json')
if __name__=='__main__':
    if len(sys.argv)==1:prepare()
    elif sys.argv[1]=='prepare':prepare(sys.argv[2],int(sys.argv[3]))
    else:
        with patch.object(review,'OUT',OUT):review.check('fixed',sys.argv[1])
