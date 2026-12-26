# SPDX-License-Identifier: MIT
"""Keep the MXR image. Preserve immutable CHR entries and use the verified host bus."""
from prepare_fps1370 import OUT as PREV, REPO, NAME, TREE
from prepare_boards1311 import edit
from pathlib import Path
import shutil,sys
BASE=PREV/'arm04'
OUT=PREV.parent/'nes-window1371'
RTL=PREV/'trial03'
MX='(nes_board_id==0x88 || (unsigned)(nes_board_id-0x9f)<2u)'

def stage(arm):
    for mode in ('debug','release'):
        dst=arm/mode/'link'
        shutil.copytree(BASE/mode/'link',dst)
        s=dst/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                data=f.read_bytes()
                for k in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    data=data.replace(k+b'1370',k+b'1371')
                assert data!=f.read_bytes()
                f.write_bytes(data)
            edit(s/'nes_checkpoint112.c',
                 (' entry_transfer=%d spi_sr=%08lx spi_cr1=%08lx',''),
                 (',nes_entry_transfer113,(unsigned long)nes_base_spi_sr116(),(unsigned long)nes_base_spi_cr116()',''))
        edit(s/'nes_resident211.c',
             (' if(changed>=256 ?', ''' /* MXR's snapshot owns exactly 4 KiB. CHR ROM at the same low
  * page index is immutable. Ignore OBJ mask bits in the high half.
  * Epoch/STOP invalidation and nonordinary keys are unchanged. */
 unsigned page=(uint16_t)key>>8;
 if(NES_MX195(nes_board_id) ? page!=0 : nes_board_id==0x88 && page!=2)return;
 if(changed>=256 ?'''))
        edit(s/'nes_native165_bulk.inc',
             ('The M4B and NROM host','The M4B, MXR and NROM host'),
             ('nes_board_id==0xa7) &&','nes_board_id==0xa7 || '+MX+') &&'))
        if arm.name in ('arm02','arm03'):
            edit(s/'nes_native_runtime165.c',
                 ('nes_board_id==0x95 || nes_board_id==0xa7)', 'nes_board_id==0x95 || nes_board_id==0xa7 || NES_MX195(nes_board_id))'),
                 ('!progress && nes_board_id==0xa7;', '!progress && (nes_board_id==0xa7 || NES_MX195(nes_board_id));'),
                 ('nes_board_id==0xa7?21:17', '(nes_board_id==0xa7 || NES_MX195(nes_board_id))?21:17'),
                 ('(nes_board_id==0xa7 && (s->prefetch_left', '((nes_board_id==0xa7 || NES_MX195(nes_board_id)) && (s->prefetch_left'))
            if arm.name=='arm03':
                # NROM interleaves the first two frames after four blocks.
                # MXR keeps its 17-block first pass even during startup.
                edit(s/'nes_native_runtime165.c',
                     ('(s->frames<2 && (s->prefetch_left&3)==1)', '(nes_board_id==0xa7 && s->frames<2 && (s->prefetch_left&3)==1)'))
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':stage(OUT/sys.argv[1])
