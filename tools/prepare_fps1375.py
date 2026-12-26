# SPDX-License-Identifier: MIT
"""Share only an unchanged frozen CHR image across one adjacent capture."""
from prepare_fps1373 import OUT as RTL,TREE,NAME,REPO,edit
import sys,shutil
OLD=RTL.parent/'nes-window1374'
BASE=OLD/'arm12'
OUT=OLD.parent/'nes-window1375'

def share(board):
    live=board/'nes_live_joint.sv'
    for key in ('.start_gen(native_generation+16\'d1)', '.retire(plan_closed204 && retire_permitted204)',
                '.collecting(native_active)', '.can_start(snapshot_ready)', '.changed(chr_changed)',
                '.ack_accept(native_ack_data[16]&&export_permitted204)'):
        assert key in live.read_text(),key
    assert 'assign retire_permitted=valid_source&&reader_drained;' in (board/'nes_capture_lease201.sv').read_text()
    assert 'if(closed||retire_valid)nf<=1;' in (board/'nes_plan_batch206.sv').read_text()
    # All physical pages clean iff there were no writes since previous start.
    assert 'clean1373<=~dirty1373' in live.read_text()
    edit(live,('.chr_unchanged(chr_unchanged)', '.chr_unchanged(&clean_pages)'),
         ('nes_mixed_snapshot1067 #(', 'nes_mixed_snapshot1067 #(.SHARE_CLEAN(1),'),
         (' snapshot(', ' snapshot(.live_gen(native_generation),.display_gen(captured_gen204),.display_valid(lease204),'))
    edit(board/'nes_chr_snapshot.sv',
         ('frame_unchanged<=!modified;', 'frame_unchanged<=held || !modified;'),
         ('parameter WIDTH=', 'parameter SHARE_CLEAN=0, WIDTH='),
         ('output reg frame_unchanged','''output reg frame_unchanged,
 input wire [15:0] live_gen,display_gen,input wire display_valid'''),
         ('reg [15:0] owner;', '''// The native counter changes at capture_begin. The independent
 // lease changes only at checked COMMIT, after EA. Both use clk.
 reg [15:0] saved;
 wire [15:0] owner=SHARE_CLEAN ? live_gen : saved;'''),
         ('assign reply_gen = owner;', 'assign reply_gen = SHARE_CLEAN ? display_gen : owner;'),
         ('read_gen==owner', 'read_gen==reply_gen'),
         ('assign ready=!reset && held', 'assign ready=(!SHARE_CLEAN || display_valid) && !reset && held'),
         ('assign can_start=!reset && !held && clean && !changed;', '''// The frame gate also requires idle fetch, no owned frame and no
 // release. Clean stays low from the first write through rescan.
 wire borrow=SHARE_CLEAN && display_valid && !collecting;
 assign can_start=!reset && (!held || borrow) && clean && !changed && !discard;'''),
         ('owner<=0;', 'saved<=0;'),('owner<=start_gen;', 'saved<=start_gen;'),
         ('if(discard || (held && retire && retire_gen==owner))begin',
          'else if(discard || (held && retire && retire_gen==owner))begin'))

def prepare(root):
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                d=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    d=d.replace(key+b'1374',key+b'1375')
                assert d!=f.read_bytes()
                f.write_bytes(d)
        for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    root=OUT/sys.argv[1]
    if root.name.startswith('arm'):prepare(root)
    else:
        for rel in (TREE,'shared/191','shared/sh2u'):
            shutil.copytree(RTL/'fit01'/rel,root/rel)
            share(root/rel)
