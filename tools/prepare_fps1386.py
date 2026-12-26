# SPDX-License-Identifier: MIT
"""Require a drained END. Describe exactly one changed 128B group when possible."""
from prepare_fps1385 import BASE,RTL,REPO,TREE,NAME,OUT as LAST,edit,shutil,sys
import re
OUT=LAST.parent/'nes-window1386'

def receipts(src):
    live=src/'nes_live_joint.sv'
    s=live.read_text()
    width,base=re.search(r"nes_mixed_snapshot1067 #\(.*?\.WIDTH\((\d+)\),\.BASE\(18'h([0-9a-f]+)\)",s).groups()
    # 2 KiB snapshots may alias two logical groups. Retain their page mask.
    if width=='11':return
    assert width=='12' and not int(base,16)%4096
    mem=(src/'nes_checkpoint_memory.sv').read_text()
    assert 'assign changed_group=ppu_address[12:7];' in mem and 'assign chr_changed=wr;' in mem
    high=(int(base,16)>>12)&1
    if '.mx_192(mx_192)' in s:assert not high  # both 0 and 2000 have A12=0
    start=s.index(' assign fine_receipt=0;')
    end=s.index(' nes_mixed_snapshot1067 #',start)
    # 2235 has exactly one dirty group and unchanged=0. 2234 still encodes
    # all clean, multiple groups, initial fill and invalidation on discard.
    s=s[:start]+""" // receipt1386 begin
 reg [3:0] dirty1373;
 reg [4:0] group1386;
 reg several1386;
 reg [8:0] receipt1386;
 assign {fine_receipt,clean_pages}=receipt1386;
 always @(posedge clk) begin
   if(reset || (native_release_frame && (!native_geometry_valid || native_export_error!=0))) begin
     dirty1373<='1;several1386<=1;receipt1386<=0;
   end else if(capture_begin611 && snapshot_ready)begin
     if(!several1386 && |dirty1373)
       receipt1386<={1'b1,2'b00,1'bHIGH,group1386};
     else receipt1386<={1'b0,{2{~dirty1373}}};
     dirty1373<=0;several1386<=0;
   end else if(chr_changed)begin
     dirty1373[changed_group[4:3]]<=1;
     group1386<=changed_group[4:0];
     if((|dirty1373) && group1386!=changed_group[4:0])several1386<=1;
   end
 end
 // receipt1386 end
""".replace('HIGH',str(high))+s[end:]
    live.write_bytes(s.encode())

def board(src):
    edit(src/'nes_chr_snapshot.sv',
        ('wire borrow=SHARE_CLEAN && display_valid && !collecting;',
         '''// While the old snapshot is held, even a clean same-edge
 // transfer must observe checked END, matching owner and reader idle.
 wire borrow=SHARE_CLEAN && display_valid && !collecting && retire && retire_gen==owner;'''))
    receipts(src)
    # Send the last failed attempt to the next offer over two synchronized
    # stable levels. No diagnostic path feeds back into admission.
    edit(src/'nes_live_joint.sv',
        ('reg release1035,start1035;', '''reg release1035,start1035;
 reg [1:0] drop1386;
 always @(posedge clk)begin
   if(reset)drop1386<=0;
   else if(native_release_frame)
     drop1386<=snapshot_conflict ? 1 : !native_geometry_valid ? 2 : native_export_error!=0 ? 3 : 0;
 end'''),
        ('release1035<=!reset && native_release_frame;', 'release1035<=!reset && plan_closed204 && retire_permitted204;'),
        ('.source_release(release1035)', '.drop1386(drop1386),.source_release(release1035)'))
    edit(src/'nes_native_spi165.sv',
        ('module nes_native_spi165(', 'module nes_native_spi165(input wire [1:0] drop1386,'),
        ('.source_start(source_start)', '.drop1386(drop1386),.commit(ack_valid&&ack_ready),.source_start(source_start)'))
    edit(src/'nes_input_times1035.sv',
        ('input wire clk,reset,phase', 'input wire [1:0] drop1386,input wire commit,clk,reset,phase'),
        (' reg rp,cp,pp;', ''' (* altera_attribute="-name SYNCHRONIZER_IDENTIFICATION FORCED_IF_ASYNCHRONOUS" *) reg [1:0] df1386,ds1386;
 always @(posedge clk)begin df1386<=drop1386;ds1386<=df1386;end
 reg rp,cp,pp;'''),
        ('if(released)begin state<=RELEASED;age<=0;to_start<=127;to_offer<=127;end','''if(commit)begin state<=NONE;age<=0;end
   else if(released && state==NONE && !started)begin state<=RELEASED;age<=0;end'''),
        ("to_start<=state==RELEASED?age:7'd127;state<=CAPTURING;age<=0;", """// Preserve first admission across discarded captures.
    if(state!=CAPTURING)to_start<=released ? 7'd0 : state==RELEASED ? age : 7'd127;
    state<=CAPTURING;age<=0;"""),
        ("pop_first?(state==READ?age:7'd127):","pop_first?{ds1386,(state!=READ || |age[6:5]) ? 5'd31 : age[4:0]}:"))
    sdc=src/'board.sdc'
    s=sdc.read_text()
    i=s.index('set s1035 [cdc181_exact {nes_live_joint:core|start1035}]')
    entry=''.join(s[i:].splitlines(True)[:4])
    assert 'cs[0]' in entry and 'set_false_path' in entry
    additions=''.join(entry.replace('start1035',f'drop1386[{n}]').replace('cs[0]',f'df1386[{n}]') for n in range(2))
    sdc.write_bytes((s[:i]+additions+s[i:]).encode())

def prepare(root):
    for rel in (TREE,'shared/191','shared/sh2u'):
        shutil.copytree(RTL/rel,root/rel)
        board(root/rel)
if __name__=='__main__':prepare(OUT/sys.argv[1])
