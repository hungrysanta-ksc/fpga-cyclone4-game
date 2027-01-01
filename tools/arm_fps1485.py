# SPDX-License-Identifier: MIT
"""Advance the replacement scan across an OBJ burst without extra RAM."""
from arm_fps1484 import OUT as PRIOR,edit,copytree,copyfile,patch,review
import sys
OUT=PRIOR.parent/'nes-window1485'

def prepare():
    dst=OUT/'fixed'
    for m in ('release','debug'):
        src=dst/m/'link/src'
        copytree(PRIOR/'fixed'/m/'link',src.parent,dirs_exist_ok=True)
        if m=='debug':
            edit(src/'nes_checkpoint112.c',('1484','1485',2))
            edit(src/'nes_runtime_board165.inc',('buf[1]=1484;', 'buf[1]=1485;'))
            (src/'nes_h1_stm32.c').touch()
        # Keep all physical tag bits for each mask. A hint collision
        # can only change eviction order, never grant a resident hit.
        edit(src/'nes_resident211.h',('#define NES_RESIDENT211_H','''#define NES_RESIDENT211_H
static inline unsigned obj_hint1485(unsigned tag,unsigned mask){
 return (tag^(mask<<7))&32767;
}'''))
        edit(src/'nes_planner211.c',
             ('((s->physical[id1475]&127)<<8)|((unsigned)(v>>38)&255)',
              'obj_hint1485(s->physical[id1475],(unsigned)(v>>38))'))
        edit(src/'nes_resident211.c',
             ('((s->obj[j]&127)<<8)|((s->obj[j]>>16)&255)',
              'obj_hint1485(s->obj[j],s->obj[j]>>16)'),
             ('((nes_board_id==0xa7?2:4)*s->serial+i)&127',
              '((nes_board_id==0xa7?2:4)*s->serial+s->next_obj1295+i)&127'),
             ('if(!kind || !bit(s->resident[s->target],base+j) || i>=24)break;',
              '''/* At full occupancy all invalid keys were visited. Keep bit 7
     * set until BEGIN. The lower bits resume just beyond this victim.
     * A protected fallback still scans the entire ring before use. */
    if(kind)s->next_obj1295=128|((s->next_obj1295+i+1)&127);
    break;'''))
    copyfile(PRIOR/'fixed/selectors.json',dst/'selectors.json')

if __name__=='__main__':
    if len(sys.argv)==1:prepare()
    else:
        with patch.object(review,'OUT',OUT):review.check('fixed',sys.argv[1])
