# SPDX-License-Identifier: MIT
"""Compare independent changes on the same 1416 FPGA and consumer."""
import sys,shutil
from prepare_fps1416 import OUT as LAST,ARM as BASE,FINAL as RTL,TREE,NAME,REPO,edit

OUT=LAST.parent/'nes-window1417'
ARM=OUT/'steady'

def firmware(folder):
    for mode in ('debug','release'):
        dst=folder/mode/'link'
        shutil.copytree(BASE/mode/'link',dst)
        s=dst/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                data=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    data=data.replace(key+b'1416',key+b'1417')
                assert data!=f.read_bytes()
                f.write_bytes(data)
        if folder.name!='seven':
            edit(s/'nes_native_runtime165.c',
                 ('s->prefetch_left<=(s->plan.bank_history==1?33:23)','s->prefetch_left<=23'),
                 ('For warm pattern RAM, at 7 blocks, otherwise at 17','At the original 17-block cutoff'))
        changes(folder.name,s)
        for f in s.glob('nes_*.c'):f.touch()

def changes(name,s):
    if name in ('seven','seventeen'):return
    assert name in ('page','steady','short')
    edit(s/'nes_planner211.c',('width1306=32;', '''width1306=32;
    /* No fractional scroll, patch or sprite. Remap the complete visible
     * span and its HDMA origin together before offering the row. */
    if(!backdrop_used && !s->counts[2] && !s->counts[3] && !s->patch_count)
     memset(p->hofs+first[g],0,(end[g]-first[g])*sizeof *p->hofs);'''))
    if name=='short':
        edit(s/'nes_plan_service200.c',('if(!p->early)return nes_plan549_first(p);','''if(!p->early)return nes_plan549_first(p);
  if(p->bank_history==1 && !p->sent && p->count==11)return flush(p);'''))
    if name!='page':
        edit(s/'nes_native_sink165.c',('(s->plan && s->plan->sent>2) || different1393','different1393'))

if __name__=='__main__':
    for k in sys.argv[1:]:firmware(OUT/k)
