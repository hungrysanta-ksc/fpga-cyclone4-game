# SPDX-License-Identifier: MIT
"""Choose the checked column pair just after a change of scroll axis."""
import json
import shutil
from prepare_fps1435 import ARM as BASE, MODES, edit
from prepare_boards1311 import REPO
from rom_fps1436 import ARM, IMAGES

ACTIVE=json.loads((REPO/'analysis/nes-fps1433.json').read_bytes())['inventory']['active']
IDS=tuple(int(k,16) for k,name in ACTIVE.items()
          if name in {f'nes-{tree}.bi3' for tree in (*IMAGES,'m5u')})
assert len(IDS)==13 and 0xbf not in IDS


def prepare():
    for mode in MODES:
        dst=ARM/mode/'link'
        shutil.copytree(BASE/mode/'link',dst)
        src=dst/'src'
        if mode=='debug':
            for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(src/name,('1435','1436',n))
        edit(src/'nes_resident211.h',('#define LEFT1435 (nes_board_id==0x84 || nes_board_id==0xb5)',
            '#define LEFT1435 ('+' || '.join(f'nes_board_id=={b:#x}' for b in IDS)+')'))
        edit(src/'nes_planner211.c',
             ('unsigned start=(nes_board_id==0x84 || nes_board_id==0xb5) && s->counts[2]?32:0;',
              'unsigned start=LEFT1435 && s->counts[2]?32:0;'),
             ('unsigned prior1391=32;', '''extern void nes_turn1436(const struct nes_native_video165 *,bool);
 if(LEFT1435)nes_turn1436(p,regular1433);
 unsigned prior1391=32;'''))
        edit(src/'nes_native_sink165.c',
             ('uint32_t differing, keep;', '''uint32_t differing, keep;
    uint16_t last_x,last_y;
    uint8_t recent_y,pair;
    bool regular,offer;'''),
             ('maps869.keep=0;', 'maps869.regular=maps869.offer=false;maps869.keep=0;',2),
             ('static bool defer1435(','''/* A transfer hint only. The serial, changed columns, target mask and
 * independent WRAM checks still decide what can actually be omitted.
 * Advance the hint only after a successful display and never across STOP. */
void nes_turn1436(const struct nes_native_video165 *p,bool regular){
 struct right869 *h=&maps869;
 h->offer=false;
 if(!regular){h->regular=false;return;}
 unsigned dx=(p->hofs[0]-h->last_x)&511u;
 unsigned dy=(p->vofs[0]-h->last_y)&255u;
 if(!h->regular){
  h->recent_y=h->pair=0;
 }else if(dy){
  h->recent_y=(!dx && ((dy+8)&255u)<=16)?4:0;
  h->pair=0;
 }else if(((dx+8)&511u)<=16){
  h->offer=h->pair || (h->recent_y && dx);
 }else h->recent_y=h->pair=0;
 h->regular=true;
}
static bool defer1435('''),
             ('if(!LEFT1435 || !maps869.keep', 'if(!maps869.offer || !LEFT1435 || !maps869.keep'),
             ('remember869(&maps869,', '''if(LEFT1435 && maps869.regular){
  maps869.last_x=p->hofs[0];
  maps869.last_y=p->vofs[0];
  if(maps869.pair)maps869.pair=0;
  else if((uint32_t)maps869.issued1433==UINT32_MAX){
   maps869.pair=1;maps869.recent_y=0;
  }else if(maps869.recent_y)maps869.recent_y--;
 }
 remember869(&maps869,'''))
        for f in src.glob('nes_*.c'):
            f.touch()


if __name__=='__main__':
    prepare()
