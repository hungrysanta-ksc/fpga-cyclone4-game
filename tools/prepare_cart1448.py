# SPDX-License-Identifier: MIT
"""Keep the first LAG ACK check at 7 and bound the next three bursts."""
import shutil
from prepare_cart1447 import OUT as PRIOR,ARM as BASE,MODES,GAMES,rom
from prepare_boards1311 import edit
from board_jbr1448 import OUT

ARM=OUT/'trial'

def prepare():
    for mode in MODES:
        link=ARM/mode/'link'
        shutil.copytree(BASE/mode/'link',link,dirs_exist_ok=True)
        src=link/'src'
        runtime=src/'nes_native_runtime165.c'
        if mode=='debug':
            for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(src/name,('1447','1448',n))
            edit(runtime,('(last1374-1600u<3800 && now-prev>3780000u)',
                '''(nes_board_id==0xc7 ? (s->frames>1 && now-prev>5040000u) :
        (last1374-1600u<3800 && now-prev>3780000u))'''))
        edit(runtime,('if(reason!=2 || (wide && ((s->prefetch_left<=(s->plan.bank_history==1?33:23) && (s->prefetch_left&1))',
            '''/* 1448: LAG has pattern RAM. First check after 7 as before.
    * Only a pending final ACK can lend the next three groups of 4
    * (11, 15, 19). Return to pairs then. An empty status always
    * breaks immediately, and the 40-block cap and STOP stay intact. */
   if(reason!=2 || (wide && ((s->prefetch_left<=(s->plan.bank_history==1?33:23) && (s->prefetch_left&1) &&
      !(nes_board_id==0xc7 && s->plan.bank_history==1 && s->prefetch_left>21 && (s->prefetch_left&3)==3))'''))
        for path in src.glob('nes_*.c'):path.touch()
if __name__=='__main__':prepare()
