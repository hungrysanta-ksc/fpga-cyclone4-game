# SPDX-License-Identifier: MIT
"""Retain a still-valid frozen pattern image during a forced-blank tail."""
from prepare_fps1378 import OUT as LAST,OLD,NAME,TREE,REPO,edit
import re,shutil,sys
OUT=LAST.parent/'nes-window1379'
BASE=LAST/'arm07'
RTL=OLD/'fit01'

def board(src):
    # This identifier advances on a new ROM load only, never on a frame,
    # CHR store or STOP. Keep the wire ABI and saturation (no wrap/reuse).
    epoch=src/'nes_source_epoch207.sv'
    s=epoch.read_text()
    assert s.count('[31:0]')==5
    s=s.replace('[31:0]','[15:0]').replace('[15:0] live_epoch','[31:0] live_epoch')
    epoch.write_text(s.replace("32'hffffffff","16'hffff").replace("32'd1","16'd1")
                     .replace('live_epoch=epoch_sync;', "live_epoch={16'b0,epoch_sync};"))
    sdc=src/'cdc576.sdc'
    lines=sdc.read_text().splitlines(True)
    # Remove only the constraints on the deleted high Gray lanes.
    def unused(line):
        lane=re.search(r'nes_source_epoch207:content_lifetime\|gray\[(\d+)\]',line)
        return lane and int(lane[1])>=16
    kept=[line for line in lines if not unused(line)]
    assert len(lines)-len(kept)==32
    sdc.write_text(''.join(kept))
    if 'mx_epoch' in (src/'board.sdc').read_text():
        edit(src/'board.sdc',('$mx_epoch] != 32','$mx_epoch] != 16'))
    # The visible portion uses the immutable prior CHR snapshot.  The
    # existing dirty-page receipt still sees EVERY store, also in blank.
    edit(src/'nes_live_joint.sv',('.collecting(native_active)', '.collecting(native_active && (|native_display_mask[4:3]))'))
    snap=src/'nes_chr_snapshot.sv'
    # Keep the original write collision path. On a later enable,
    # the previous-write flag suffices to reject the frame before join.
    # The normal exporter discard restarts the scan in that case.
    edit(snap,('     if(!held)begin','''     if(SHARE_CLEAN && held && collecting && after_capture)conflict<=1;
     if(!held)begin'''))

def prepare(root):
    for rel in (TREE,'shared/191','shared/sh2u'):
        shutil.copytree(RTL/rel,root/rel)
        board(root/rel)

if __name__=='__main__':prepare(OUT/sys.argv[1])
