# SPDX-License-Identifier: MIT
"""Connect the common blank BG detector to a 64 KiB snapshot writer."""
import shutil
from pathlib import Path
from prepare_fps1439 import ARM as BASE, OUT as PRIOR, MODES, IDS, edit
from test_fps1438 import change

OUT=PRIOR.parent/'nes-window1440'
ARM=OUT/'trial'


def connect(dst, width=16):
    assert width in (16,18)
    memory=dst/'nes_checkpoint_memory.sv'
    s=memory.read_text()
    assert 'wire commit=free_bus && copying && primed && slot && !held;' in s
    assert f'dirty[clear_mem || changed ? target[{width-1}:6]:cursor[{width-1}:6]]<=!clear_flag;' in s
    s=change(s,'input wire held, output wire stable, invalid,',
             'input wire held, output wire stable, invalid, blank_bg,')
    s=change(s,'patterns(.clk(clk)','patterns(.blank_bg(blank_bg),.clk(clk)')
    s=change(s,'input wire held,output wire stable,invalid,',
             'input wire held,output wire stable,invalid,blank_bg,')
    anchor=' wire commit=free_bus && copying && primed && slot && !held;'
    s=change(s,anchor,anchor+"""
 // The address sampled here is the high-plane fetch on the very
 // edge that registers event_data. No additional PPU or SRAM cycles.
 nes_blank_index1440 index_bg(.clk(clk),.copy_byte(commit),.offset(cursor),
   .value(ram_q),.lookup(addr[15:4]),.blank(blank_bg));""")
    if width!=16:
        s=change(s,'nes_blank_index1440 index_bg',f'nes_blank_index1440 #(.AW({width})) index_bg')
        s=change(s,'.lookup(addr[15:4])',f'.lookup(addr[{width-1}:4])')
    memory.write_text(s+'\n'+Path(__file__).with_name('nes_blank1440.sv').read_text())
    edit(dst/'nes_live_joint.sv',
         ('wire chr_grant,chr_req;', 'wire chr_grant,chr_req,blank_bg;'),
         ('local_memory(.held(held)', 'local_memory(.blank_bg(blank_bg),.held(held)'),
         ('native_frame(.snapshot_conflict(', 'native_frame(.blank_bg(blank_bg),.snapshot_conflict('))
    connect_events(dst)


def connect_events(dst):
    for name in ('nes_native_capture201','nes_native_frame201'):
        edit(dst/(name+'.sv'),('input wire snapshot_conflict,','input wire blank_bg,snapshot_conflict,'))
    edit(dst/'nes_native_frame201.sv',
         (' nes_native_compact181 compact(',''' wire [63:0] compact_event;
 nes_blank_bg1440 share_bg(.clk(clk),.clear(reset || release_frame || start),
  .valid(fetch_event),.blank(blank_bg),.fetch(fetch_data),.compact_event(compact_event));
 nes_native_compact181 compact('''),
         ('.event_data(fetch_data),.query(accept_query', '.event_data(compact_event),.query(accept_query'))


def prepare():
    dst=ARM/'cool'
    shutil.copytree(BASE/'cool',dst)
    connect(dst)
    for mode in MODES:
        link=ARM/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        src=link/'src'
        if mode=='debug':
            for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(src/name,('1439','1440',n))
        for f in src.glob('nes_*.c'):
            f.touch()


if __name__=='__main__':
    prepare()
