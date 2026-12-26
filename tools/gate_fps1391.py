# SPDX-License-Identifier: MIT
"""Actual snapshot module and extracted 7:257 gate. Sweep END around the
clean boundary and replay the order, values and scanline-7 counts of stores.
Read-drain is a stimulus, not sampled from the console."""
from prepare_fps1391 import OUT,LAST,TREE,REPO
from test_fps1372 import spi
import json

def test(root):
    src=root/TREE
    live=(src/'nes_live_joint.sv').read_text()
    frame=(src/'nes_native_frame201.sv').read_text()
    receipt=live.split('// receipt1386 begin')[1].split('// receipt1386 end')[0]
    code=(REPO/'tools/repair_fps1387.sv').read_text().split(' initial begin')[0].replace('// INSERT_RECEIPT',receipt)
    stores=[q for q in json.loads((LAST/'capture/writes.json').read_bytes()) if 1821<=q[0]<=1831 and q[1]>=0]
    assert [q[1] for q in stores]==list(range(4096))
    assert [sum(f==n for f,*_ in stores) for n in (1828,1829,1830)]==[289,2120,1687]
    ends=[]
    for n in (1829,1830):
        row=[a for f,a,_,d,m in stores if f==n and 7*341<=d<7*341+257 and m&24==0]
        assert len(row)==6
        ends.extend((row[0],row[-1]+1))
    data=root/'stores.hex'
    data.write_text(''.join('%02x\n'%q[2] for q in stores))
    code+="""
 bit tap_ce,hold_core,active,fetch_owned,owned,release_frame,initialized=1;
 bit [8:0] scanline,cycle;
 bit [7:0] native_display_mask;
 wire [8:0] dot=cycle;
 STREAM
 wire ppu_ce=tap_ce && GATE;
 wire eligible=FRAME;
 wire observed=BEGIN_EXPR;
 bit [7:0] bytes1391[0:4095];
 task automatic edge1391(input bit ok);
   scanline=7;cycle=257;tap_ce=1;#0;
   if(observed!==ok)$fatal(1,"edge expected %b actual %b",ok,observed);
   tap_ce=0;
 endtask
 task automatic write1391(input int l,input int h);
   for(int k=l;k<h;k++)begin store_addr=k;store_data=bytes1391[k];changed=1;tick();end
   changed=0;#0;
 endtask
 task automatic line1391;
   tap_ce=1;cycle=0;tick();tap_ce=0;
 endtask
 initial begin
   $readmemh("FILE",bytes1391);
   for(int j=0;j<4096;j++)mem[j]=j[7:0]^8'hac;
   reset=1;repeat(3)tick();reset=0;#0;await_ready(4097);admit();
   edge1391(0);
   retire=1;retire_gen=live_gen-1'b1;edge1391(0);
   retire_gen=live_gen;edge1391(1);
   hold_core=1;edge1391(0);hold_core=0;
   fetch_owned=1;edge1391(0);fetch_owned=0;
   release_frame=1;edge1391(0);release_frame=0;
   owned=1;edge1391(0);owned=0;
   changed=1;edge1391(0);changed=0;
   start=1;tick();start=0;live_gen++;display_gen=live_gen;retire=0;tick();
   if(!dut.held)$fatal(1,"lost same-edge ownership");
   close_reader();edge1391(1);
   write1391(0,L1);line1391();write1391(L1,H1);edge1391(0);
   if(!can_start || !uploading1377)$fatal(1,"1829");
   write1391(H1,L2);line1391();write1391(L2,H2);edge1391(0);
   if(!can_start || !uploading1377)$fatal(1,"1830");
   write1391(H2,4096);line1391();edge1391(1);admit();
   $display("PASS gate1391 clean, stale, held, busy, blank upload and all 4096 bytes");
   $finish;
 end
endmodule
"""
    code=code.replace('STREAM',live[live.index(' reg seen1377'):live.index('nes_native_capture201 native_frame')])
    code=code.replace('GATE;',live.split('.ppu_ce(tap_ce && ')[1].split('),.rom_fault')[0]+';')
    code=code.replace('FRAME;',frame.split('wire start=')[1].split(';')[0]+';')
    code=code.replace('BEGIN_EXPR;',frame.split('assign capture_begin=')[1].split(';')[0].replace('start','eligible')+';')
    for name,v in zip(('L1','H1','L2','H2'),ends):code=code.replace(name,str(v))
    code=code.replace('FILE',data.resolve().as_posix())
    spi.run('gate1391',src,'repair1387',code,'nes_chr_snapshot',OUT=root)
