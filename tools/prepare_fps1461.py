# SPDX-License-Identifier: MIT
"""Use the existing checked END split on the MMC1 CHR-RAM board."""
from shutil import copytree
import sys
from prepare_cart1460 import OUT as PREV,IMAGES,edit
from prepare_fps1414 import split_snapshot,hold_gate

OUT=PREV.parent/'nes-window1461'
ARM=OUT/'trial'
OLD=IMAGES/'ms/board'
BOARD=OUT/'board'

def board(src=OLD,dst=BOARD):
    copytree(src,dst)
    split_snapshot(dst)
    hold_gate(dst)

def intervals(src):
    # D2 already includes seven bits of timing data, covered by its CRC.
    # Pin this input's timing before prefetch can start on the next one.
    edit(src/'nes_native_runtime165.c',
         ('  ptrcache[1857]=nes_cost471_now();',"""  {ptrcache[1857]=nes_cost471_now();ptrcache[1865]=1;}"""),
         ('  if(opcode==0xd2 && s->receiver->state==NES_NATIVE165_COMPLETE)',"""  if(ok && opcode==0xd2 && ptrcache[1865]<0x1000000)
   ptrcache[1865]=(ptrcache[1865]<<8)|(rx[5]>>1);
  if(opcode==0xd2 && s->receiver->state==NES_NATIVE165_COMPLETE)"""),
         ('  uint32_t first1310=',"""  bool timed_ms=!movement_slot && (nes_board_id==0x85 || nes_board_id==0x8f);
  uint32_t stamps=timed_ms && ptrcache[1865]>=0x1000000 ? ptrcache[1865]<<8 : 0;
  uint32_t first1310="""),
         ('   if(ptrcache[1861]<12',"""   // MS records the longest interval of each five-second bin.
   if(timed_ms)slot=nes_budget210.bin;
   else if(ptrcache[1861]<12"""),
         ('window[2]=__builtin_popcountll(s->resident->map_upload);',
          'window[2]=stamps|__builtin_popcountll(s->resident->map_upload);'))

def firmware(mode):
    link=ARM/mode/'link'
    copytree(PREV/'trial'/mode/'link',link)
    src=link/'src'
    if mode=='debug':
        intervals(src)
        for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
            edit(src/name,('1460','1461',n))
    edit(src/'nes_native165_bulk.inc',('The JBR,','The MS, JBR,'),
         ('bool host=((unsigned)(nes_board_id-0xc6)', 'bool host=(nes_board_id==0x85 || nes_board_id==0x8f || (unsigned)(nes_board_id-0xc6)'))
    for p in src.glob('nes_*.c'):p.touch()

if __name__=='__main__':
    if 'board' in sys.argv:board()
    if 'arm' in sys.argv:
        for mode in ('debug','release'):firmware(mode)
