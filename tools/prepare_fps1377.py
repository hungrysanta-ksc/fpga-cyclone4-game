# SPDX-License-Identifier: MIT
"""Do not admit a forced-blank CHR stream as an immutable image."""
from prepare_fps1376 import OUT as OLD,TREE,NAME,REPO,edit
import sys,shutil
BASE=OLD/'arm06'
RTL=OLD/'fit01'
OUT=OLD.parent/'nes-window1377'

def board(src):
    live=src/'nes_live_joint.sv'
    assert '.collecting(native_active)' in live.read_text()
    # Never skip a whole scene for blanking alone. Latch only physical
    # stores and forget them at the next line, even if rendering stays off.
    edit(live,('nes_native_capture201 native_frame(','''// CHR admission at 7:257. Do not start in a sustained blanked upload.
 reg seen1377,stream1377;
 always @(posedge clk)begin
   if(reset || (tap_ce && cycle==0))begin
     seen1377<=0;stream1377<=0;
   end else if(chr_changed)begin
     seen1377<=1;stream1377<=seen1377;
   end
 end
 wire uploading1377=stream1377 && !(|native_display_mask[4:3]);
nes_native_capture201 native_frame('''),
         ('(snapshot_ready && !hold_core)', '(snapshot_ready && !hold_core && !uploading1377)'))
    # Invalidate a conflicting collector before geometry publication.
    # This is neither STOP nor retirement. It cannot clear a display lease.
    edit(src/'nes_capture_lease201.sv',
         ('module nes_capture_lease201(', 'module nes_capture_lease201 #(parameter EARLY_DROP=0)('),
         ('output reg waiting_display,output reg fault','output reg waiting_display,output reg fault,input wire invalid_active'),
         ('assign release_frame=stop||export_release||fault||lost||bad_retire;', '''wire cancel_active=EARLY_DROP && invalid_active && capturing && export_permitted && !frame_owned;
 assign release_frame=stop||export_release||fault||lost||bad_retire||cancel_active;'''))
    edit(src/'nes_native_capture201.sv',
         ('nes_capture_lease201 ownership(','''nes_capture_lease201 #(.EARLY_DROP(1)) ownership(
  .invalid_active(active && snapshot_conflict && !rom_fault),'''))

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
                    d=d.replace(key+b'1376',key+b'1377')
                assert d!=f.read_bytes()
                f.write_bytes(d)
        for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    root=OUT/sys.argv[1]
    if root.name.startswith('arm'):prepare(root)
    else:
        for rel in (TREE,'shared/191','shared/sh2u'):
            shutil.copytree(RTL/rel,root/rel)
            board(root/rel)
