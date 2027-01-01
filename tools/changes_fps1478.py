# SPDX-License-Identifier: MIT
"""Isolate the two changes in 1477 from a clean 1476 ARM."""
from prepare_boards1311 import edit
from changes_fps1477 import apply as both

def apply(src,trial):
    if trial in ('map','tail'):
        restore=src/('nes_native_sink165.c' if trial=='map' else 'nes_planner211.c')
        original=restore.read_bytes()
        both(src,'dense')
        restore.write_bytes(original)
        return
    # Keep the dense pair priming, restore 1476's tail admission.
    apply(src,'map')
    path=src/'nes_resident211.c'
    # A full table first protects this frame's future references. For
    # unprotected candidates, prefer a slot absent on the destination
    # within the first 24 positions. Past that point accept the first
    # eligible slot. Retain 1476's all-protected fallback and exact check.
    if trial=='final':trial='bank'
    if trial.startswith('rotate'):
        step=int(trial[6:])
        assert step in (0,1,2,8,16)
        edit(path,('(nes_board_id==0xa7?2:4)*s->serial',f'(nes_board_id==0xa7?2:{step})*s->serial'))
    elif trial=='split':
        edit(path,('   if(bit(s->used,base+j))continue;', '''   if(kind && q->mask!=255)j=127-j;
   if(bit(s->used,base+j))continue;'''))
    elif trial=='partial':
        edit(path,(')){slot=j;break;}', ''')){
    slot=j;
    if(!kind || (s->obj[j]>>16)!=255 || i>=24)break;
   }'''))
    elif trial in ('bank','short','run'):
        opt=' || (j && bit(s->dirty,base+j-1))' if trial=='run' else ''
        edit(path,(')){slot=j;break;}', ''')){
    slot=j;
    if(!kind || !bit(s->resident[s->target],base+j) || i>=LIMIT EXTRA)break;
   }'''.replace('LIMIT','8' if trial=='short' else '24').replace(' EXTRA',opt)))
    else:raise ValueError(trial)
