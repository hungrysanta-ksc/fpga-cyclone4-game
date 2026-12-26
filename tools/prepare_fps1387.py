# SPDX-License-Identifier: MIT
"""Repair a single known CHR group only after the old reader is idle."""
from prepare_fps1386 import TREE,OUT as LAST,NAME,REPO,edit,shutil,sys
OUT=LAST.parent/'nes-window1387'
BASE=LAST/'arm01'
RTL=LAST/'fit01'

def board(src):
    live=src/'nes_live_joint.sv'
    fine='// receipt1386 begin' in live.read_text()
    if fine:
        # The receipt tracks every physical write since capture, even when
        # rendering is disabled. Snapshot storage uses bits 11:0 in this case.
        assert '.WIDTH(12)' in live.read_text()
        edit(live,('snapshot(.store_addr',"""snapshot(.repair1387({!several1386 && (|dirty1373),group1386}),.store_addr"""),
            ('.SHARE_CLEAN(1),.WIDTH(12)', '.REPAIR1387(1),.SHARE_CLEAN(1),.WIDTH(12)'))
        edit(src/'nes_chr_snapshot.sv',
             ('parameter SHARE_CLEAN=0,','parameter SHARE_CLEAN=0, REPAIR1387=0,'),
             ('input wire [15:0] start_gen','input wire [5:0] repair1387,input wire [15:0] start_gen'),
             (' reg copying,valid_scan',""" reg short1387;
 // The store on the retirement edge is not yet in the receipt.
 // A cold scan, discard or ambiguous receipt always restarts at zero.
 wire exact1387=REPAIR1387 && repair1387[5] && !changed && !discard;
 reg copying,valid_scan"""),
             ('prior<=0;valid_scan<=0;copying<=1;clean<=0;', 'short1387<=0;prior<=0;valid_scan<=0;copying<=1;clean<=0;'),
             ('if(valid_scan && (&prior))', 'if(valid_scan && (&prior[6:0]) && (short1387 || (&prior[WIDTH-1:7])))'),
             ('held<=1;saved<=start_gen;', 'short1387<=0;held<=1;saved<=start_gen;'),
             ('if(held && (!clean || changed))begin copying<=1;valid_scan<=0;prior<=0;end',
              """if(held && (!clean || changed))begin
         copying<=1;valid_scan<=0;short1387<=exact1387;
         prior<=exact1387 ? {repair1387[4:0],7'd0} : 12'd0;
       end"""))
    # First winner wins ties. Once an entire suffix or the longest
    # representable run matches, no later distance can improve it.
    edit(src/'nes_geometry_sender653.sv',
        ('if(lane==3)state<=CHOOSE;',"""if(lane==3 || (state==SEARCH && (length==32 || address[7:1]==cells)))state<=CHOOSE;"""))

def prepare(root):
    for rel in (TREE,'shared/191','shared/sh2u'):
        shutil.copytree(RTL/rel,root/rel)
        board(root/rel)
if __name__=='__main__':prepare(OUT/sys.argv[1])
