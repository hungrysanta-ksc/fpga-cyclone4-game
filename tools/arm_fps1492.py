# SPDX-License-Identifier: MIT
"""1492: keep 1491 receivers and run checked OBJ accounting four lines at once."""
from arm_fps1491 import OUT as PRIOR, edit, copytree, copyfile, patch, review
import sys
BASE=PRIOR.parent/'nes-window1492'
OUT=BASE/'release1492'

def prepare(trial='fixed'):
    assert trial in ('fixed','objects','late','wide')
    dst=BASE/'selected1492/fixed' if trial=='wide' else OUT/trial
    for mode in ('release','debug'):
        if trial not in ('fixed','wide') and mode=='debug':continue
        src=dst/mode/'link/src'
        prior=PRIOR/'fixed'/mode/'link'
        if not src.exists():copytree(prior,src.parent)
        for name in ('nes_checkpoint112.c','nes_runtime_board165.inc','nes_planner211.c','nes_native_sink165.c'):
            copyfile(prior/'src'/name,src/name)
        if mode=='debug':
            edit(src/'nes_checkpoint112.c',('1491','1492',2))
            edit(src/'nes_runtime_board165.inc',('buf[1]=1491;', 'buf[1]=1492;'))
            (src/'nes_h1_stm32.c').touch()
        edit(src/'nes_planner211.c',("""   for(unsigned y=top;y<(unsigned)top+8;y++){
    if(rank_used[y]==rank+1||++visible[y]>8)return fail(p,10);
    rank_used[y]=(uint8_t)(rank+1);
    if(++evaluation[y]>32)return fail(p,12);
   }""","""   /* Each byte is one line. Accepted counts are <=8 and <=32, so
    * neither increment nor threshold addition carries across a lane.
    * memcpy also permits any sprite Y alignment. Rank bytes are 0..64. */
   for(unsigned y=top;y<(unsigned)top+8;y+=4){
    uint32_t r,v,e,owner=(rank+1)*0x01010101u;
    memcpy(&r,rank_used+y,4);memcpy(&v,visible+y,4);memcpy(&e,evaluation+y,4);
    r^=owner;
    v+=0x01010101u;e+=0x01010101u;
    if(((r-0x01010101u)|(v+0x77777777u))&0x80808080u)return fail(p,10);
    if((e+0x5f5f5f5fu)&0x80808080u)return fail(p,12);
    memcpy(rank_used+y,&owner,4);memcpy(visible+y,&v,4);memcpy(evaluation+y,&e,4);
   }"""))
        if trial!='objects':
            edit(src/'nes_native_sink165.c',('   unsigned skip=2*__builtin_ctz(lo);',"""   /* A checked run may leave a wide clean seam. Keep callback
    * boundaries unchanged for paired and early sends. Never split a row. */
   if(early<2 && !adjacent && count>1 && LARGE){
    for(unsigned j=first+1;j<g;j++){
     uint32_t a=cols1491[0][j-1]|cols1491[1][j-1];
     uint32_t b=cols1491[0][j]|cols1491[1][j];
     if(a && b && __builtin_clz(a)+__builtin_ctz(b)>=24){
      g=j;count=g-first;n=count*64;hi=a;break;
     }
    }
   }
   unsigned skip=2*__builtin_ctz(lo);""".replace("LARGE",{"late":"!early","wide":"1","fixed":"__builtin_popcount((uint32_t)mask)>=20"}[trial])))
    copyfile(PRIOR/'fixed/selectors.json',dst/'selectors.json')

if __name__=='__main__':
    if len(sys.argv)==1:prepare()
    elif sys.argv[1]=='prepare':prepare(sys.argv[2])
    else:
        with patch.object(review,'OUT',OUT):review.check('fixed',sys.argv[1])
