# SPDX-License-Identifier: MIT
"""Extend the proven 32-row scrolling map to M5U. The collector and consumer stay at 1431."""
import shutil
import sys
from prepare_fps1431 import ARM as BASE, OUT as PRIOR, IDS, MODES, edit

OUT=PRIOR.parent/'nes-window1432'
ARM=OUT/'motion'


def build(trial):
    if trial not in ('motion','columns','actors'):
        raise ValueError(trial)
    for mode in MODES:
        dst=OUT/trial/mode/'link'
        shutil.copytree(BASE/mode/'link',dst)
        src=dst/'src'
        if mode=='debug':
            for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2)]:
                edit(src/name,('1431','1432',n))
            edit(src/'nes_budget210.c',
                 ('movement->edition=1431;', 'movement->edition=1432;'),
                 ('movement_slot=slot==1 && rom==0x9ac62bb9u;',
                  'movement_slot=(rom==0x9ac62bb9u && slot>=1 && slot<=4)?slot:0;'),
                 ('void dq4_new_session(void){movement_slot=0;}',
                  'void dq4_new_session(void){movement_slot=0;memset(movement_save,0,sizeof movement_save);}'))
        # Only placement changes. Keep the normal stale mask for EACH bank,
        # the warm-up, and all existing exception, patch and backdrop guards.
        edit(src/'nes_planner211.c',
             ('if((nes_board_id==0x81 || nes_board_id==0x82 || nes_board_id==0x94 ||',
              'if((nes_board_id==0x84 || nes_board_id==0xb5 ||\n     nes_board_id==0x81 || nes_board_id==0x82 || nes_board_id==0x94 ||'))
        if trial=='columns':
            columns(src)
        if trial=='actors':
            actors(src)
        for f in src.glob('nes_*.c'):
            f.touch()


def actors(src):
    # M5U supports an aligned, variable-length op8. Keep the existing DATA
    # limits and confirm every byte after the last live entry before encoding.
    edit(src/'nes_native_sink165.c',
         ('p->oam,p->objects || p->groups*8>=224','p->oam,p->objects?p->objects:p->groups*8>=224'),
         (' if(!objects || different1393(b+112,b+116,396))',
          ''' unsigned first=112;
 if((nes_board_id==0x84 || nes_board_id==0xb5) && objects>28 && objects<=48)
  first=objects*4;
 if(!objects || different1393(b+first,b+first+4,508-first))'''),
         ('packet(s,2,4,0,b,112)&&packet_wire(s,8,4,112,b+112,4,400)',
          'packet(s,2,4,0,b,first)&&packet_wire(s,8,4,first,b+first,4,512-first)'))


def columns(src):
    # Candidate for measurement only. M5U has the older 23-row rather than
    # 24-row right column client. Never suppress suffix rows 55..63.
    edit(src/'nes_native_sink165.c',
         ('h->keep=nes_board_id==0x95;',
          'h->keep=nes_board_id==0x95 || nes_board_id==0x84 || nes_board_id==0xb5;'),
         ('  if(g==32 && nes_board_id==0x95 &&', '''  if(g==32 && (nes_board_id==0x84 || nes_board_id==0xb5) &&
     !(uint32_t)mask && ((mask>>32)&0x7fffffu)==0x7fffffu &&
     !s->disable_column && s->serial>2 && maps869.keep && maps869.differing!=UINT32_MAX){
   if(!p->hdma_size || early==2)return true;
   uint16_t payload[76];
   unsigned n=right_packet869(&maps869,(const mapword869 *)(p->map+2048),s->serial,payload);
   if(n){
    if(!packet(s,early?26:10,2,2048,(const uint8_t *)payload,n))return false;
    g=55;s->map_next=55;s->map_pair683=false;pair=false;
    if(early==1)return true;
    continue;
   }
  }
  if(g==32 && nes_board_id==0x95 &&'''))


if __name__=='__main__':
    build(sys.argv[1])
