# SPDX-License-Identifier: MIT
"""Attach blank detection at the mirror write, before compacting BG events."""
from pathlib import Path
import shutil
from prepare_fps1440 import (ARM as BASE, OUT as PRIOR, MODES, IDS, edit,
                             connect, connect_events)

OUT=PRIOR.parent/'nes-window1441'
ARM=OUT/'trial'
SOURCES={'n19r':OUT.parent/'nes-window1438/n19r/fit/inputs',
         'm5f':OUT.parent/'nes-window1413/w04/fit/inputs'}


def connect_m5f(dst):
    f=dst/'nes_chr_snapshot.sv'
    # Sample the SRAM write pulse, not SETUP (which can stall without slot).
    edit(f,(' input wire slot, clk,',' input wire [8:0] bg_lookup,output wire blank_bg,\n input wire slot, clk,'),
         (' assign we_n=reset || state!=WRITE;',""" assign we_n=reset || state!=WRITE;
 nes_blank_index1440 #(.AW(13)) index_bg(.clk(clk),.copy_byte(!we_n),
  .offset(bus_addr),.value(write_data),.lookup(bg_lookup),.blank(blank_bg));"""))
    with f.open('ab') as h:
        h.write(b'\n'+Path(__file__).with_name('nes_blank1440.sv').read_bytes())
    edit(dst/'nes_live_joint.sv',
         ('nes_chr_snapshot snapshot(.slot(slot)',"""wire blank_bg;
 nes_chr_snapshot snapshot(.bg_lookup(ppumem_addr[12:4]),.blank_bg(blank_bg),.slot(slot)"""),
         ('native_frame(.snapshot_conflict(', 'native_frame(.blank_bg(blank_bg),.snapshot_conflict('))
    connect_events(dst)


def prepare():
    for tree,src in SOURCES.items():
        dst=OUT/tree/tree
        shutil.copytree(src,dst)
        if tree=='n19r':
            connect(dst,18)
        else:
            connect_m5f(dst)
    for mode in MODES:
        link=ARM/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        src=link/'src'
        if mode=='debug':
            for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(src/name,('1440','1441',n))
        for f in src.glob('nes_*.c'):
            f.touch()


if __name__=='__main__':
    prepare()
