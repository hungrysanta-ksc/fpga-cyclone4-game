# SPDX-License-Identifier: MIT
"""Preserve complete PPU scanlines when the last compact map is full."""
import sys,shutil
from prepare_boards1311 import edit
from prepare_boards1359 import OUT as PRIOR,NAME,TREE
OUT=PRIOR.parent/'nes-window1360'

def board(root):
    dst=root/TREE
    shutil.copytree(PRIOR/'trial01'/TREE,dst)
    edit(dst/'nes_native_compact181.sv',
         (' assign row_needs_patch=pixel_split || row_bad || (column!=33 && !empty_row);',''),
         (' wire [5:0] selected_group=', ''' // Once 32 groups are occupied, only a row needing a new map
 // consumes a raw slot. Existing rows can still reuse group 31.
 // The pixel store verifies all 256 samples and rejects an eighth slot.
 wire map_spill=group_count[5] && changed && column==33;
 assign row_needs_patch=map_spill || pixel_split || row_bad || (column!=33 && !empty_row);
 wire [5:0] selected_group='''))
def pipelined(root):
    board(root)
    # Mirror the existing low_full flag on the high half. The preset ROM
    # sizes are 64 KiB aligned. A disabled counter holds both carry flags.
    loader=root/TREE/'nes_rom_loader.sv'
    edit(loader,(' reg low_full;',""" reg low_full;
 reg page_full;
 always @(posedge mem_clk or posedge reset)
  if(reset)page_full<=0;
  else if(count_update)page_full<=count_increment_data && loaded_bytes[15:0]==16'hfffe;"""))
    for i in range(16,22):
        old=f'low_full && (&loaded_bytes[{i-1}:8])'
        new='page_full' if i==16 else f'page_full && (&loaded_bytes[{i-1}:16])'
        edit(loader,(old,new))
    edit(loader,('low_full && &loaded_bytes[16:8]', 'page_full && loaded_bytes[16]'))

def arm(root):
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(PRIOR/'arm01'/mode/'link',link)
        if mode=='debug':
            s=link/'src'
            count=0
            for f in [*s.glob('nes_*.c'),s/'nes_runtime_board165.inc']:
                original=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1359')
                    data=data.replace(prefix+b'1359',prefix+b'1360')
                if original!=data:f.write_bytes(data)
            assert count==7
        for f in (link/'src').glob('nes_*.c'):f.touch()

if __name__=='__main__':{'board':board,'pipeline':pipelined,'arm':arm}[sys.argv[2]](OUT/sys.argv[1])
