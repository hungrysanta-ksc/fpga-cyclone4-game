# SPDX-License-Identifier: MIT
"""Independent 19-block, 6-row and credit-first switches based on 1382."""
from arm_fps1382 import OUT as CONTROL, RTL, REPO, NAME, edit, shutil, sys
from arm_fps1383 import OUT as LAST
OUT=LAST.parent/'nes-window1384'
BASE=CONTROL/'map15'

def prepare(root):
    opts=set(root.name.split('_'))
    assert opts<=set('base early drain long idle'.split())
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                d=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    d=d.replace(key+b'1382',key+b'1384')
                assert d!=f.read_bytes()
                f.write_bytes(d)
        if 'early' in opts:
            edit(s/'nes_planner211.c',('if((g>=9 || (g==3','if((g>=6 || (g==3'))
        if 'long' in opts:
            # In short fills polling E8 can overlap the last tile with the map.
            # For sustained fills collect the actual receipt instead of re-reading the owned token.
            edit(s/'nes_plan_service200.c',('if(p->bank_history==2 && !complete485(p))return false;',
              'if((p->bank_history==2 || (p->bank_history && p->sent>=4)) && !complete485(p))return false;'))
        if 'idle' in opts:
            # No request for this generation has reached the tile producer.
            # Leave queue pressure checks above, and the E8 before E9 intact.
            edit(s/'nes_plan_service200.c',
                 ('p->window->sent-p->bulk_until)>=3))return true;',
                  'p->window->sent-p->bulk_until)>=3))return true;\n if(!p->sent){*ready=true;return nes_plan200_valid(p);}'))
        if 'drain' in opts:
            limit=21
            edit(s/'nes_native_runtime165.c',('s->prefetch_left<=23',f's->prefetch_left<={limit}'),
                 ('At the original 17-block cutoff',f'At the {40-limit}-block cutoff'))
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
