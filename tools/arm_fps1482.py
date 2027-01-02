# SPDX-License-Identifier: MIT
"""Recover repeated identity rows separated by an alternate CHR fetch."""
from boot_fps1481 import BASE,OUT as PRIOR,edit
from shutil import copytree,copyfile
from unittest.mock import patch
import check_review1468 as review
import sys
OUT=BASE.parent/'nes-window1482'

def prepare():
    root=OUT/'fixed'
    for mode in ['debug','release']:
        old=PRIOR/'fixed' if mode=='debug' else BASE/'edge'
        src=root/mode/'link/src'
        copytree(old/mode/'link',src.parent,dirs_exist_ok=True)
        if mode=='debug':
            for n,c in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(src/n,('1481','1482',c))
            # The retired movement experiment always sets the slot to zero.
            edit(src/'nes_frame900.h',('extern unsigned char movement_slot;', 'enum { movement_slot=0 };'))
            edit(src/'nes_budget210.c',('uint8_t movement_slot;',''),('movement_slot=0;','',2))
            for n in ('nes_h1_stm32','nes_native_runtime165','nes_menu_diagnostic','nes_plan_service200','nes_sink_window184'):
                (src/(n+'.c')).touch()
        plan=src/'nes_planner211.c'
        s=plan.read_text()
        # The following generic same-map branch already subsumes the
        # older four board checks when the exception count is zero.
        s=s[:s.index('  /* SXROM can return')]+s[s.index('  /* All 33 tags'):]
        plan.write_bytes(s.encode())
        edit(plan,(' bool compact1158=false;', ' unsigned compact1158=0;'),
          ('&& !(special_maps & (UINT32_C(1)<<g))){','&& (compact1158==2 ? !p->hdma[y] : !(special_maps & (UINT32_C(1)<<g)))){'),
          ('if(e==bank[h] && !(special_maps & (UINT32_C(1)<<other)) &&','if(e==bank[h] && (compact1158==2 ? !p->hdma[first[h]] : !(special_maps & (UINT32_C(1)<<other))) &&'),
          ('  if(fixed1444)split=(y&7)==0;', '''  /* No exception can change an already shared identity row. */
  if(compact1158==2 && prior_fine<8 && p->hdma[y]!=p->hdma[y-1])split=true;
  if(fixed1444)split=(y&7)==0;'''),
          (s[s.index('   if((!wave && nes_board_id!=0x7c'):s.index('  }first[groups]')],'''   /* No map offer, tile allocation or upload before this retry.
    * On unshifted maps only, distinguish alternate fetches by scanline.
    * Reuse requires a whole identical 33-cell map and the same palette.
    * Return the scratch bytes before the slot cache becomes live. */
   if(!wave || compact1158)
    for(unsigned i=0;i<224;i++)if((s->raster[i]>>15)&31)return fail(p,5);
   if(compact1158){
    if(compact1158==2 || !s->counts[3])return fail(p,5);
    wave=false;
    for(unsigned i=0;i<s->counts[3];i++)p->hdma[((s->exceptions[i]>>6)&8191)/33]=1;
   }
   compact1158++;goto retry1158;
'''),
          (' unsigned origin=0;', ' if(compact1158==2)memset(p->hdma,0,224);\n unsigned origin=0;'))
    copyfile(BASE/'edge/selectors.json',root/'selectors.json')
if __name__=='__main__':
    if len(sys.argv)==1:prepare()
    else:
        with patch.object(review,'OUT',OUT):review.check('fixed',sys.argv[1])
