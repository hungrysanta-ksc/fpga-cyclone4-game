# SPDX-License-Identifier: MIT
"""Replay actual CHR store addresses around the 7:257 eligibility boundary.
The reader end is swept, not inferred from hardware ACK time.
"""
from prepare_fps1387 import OUT,RTL,TREE,REPO
from test_fps1372 import spi
import json

def test(root):
    writes=json.loads((OUT/'capture/writes.json').read_bytes())
    src=root/TREE
    live=(src/'nes_live_joint.sv').read_text()
    frame=(src/'nes_native_frame201.sv').read_text()
    receipt=live.split('// receipt1386 begin')[1].split('// receipt1386 end')[0]
    code=(REPO/'tools/repair_fps1387.sv').read_text().split(' initial begin')[0]
    prior=(RTL/TREE/'nes_chr_snapshot.sv').read_text().replace('module nes_mixed_snapshot1067','module old1386')
    use=code[code.index(' nes_mixed_snapshot1067 #'):code.index(' always #1')]
    use=use.replace('nes_mixed_snapshot1067','old1386').replace('.REPAIR1387(1),','').split(',.repair1387')[0]+');'
    use=use.replace('dut(', 'old(').replace('.scan_data,','.scan_data(old_q),').replace('.scan_addr,','.scan_addr(old_addr),')
    use=use.replace('.can_start,.conflict,','.can_start(old_ok),.conflict(),')
    use=use.replace('.ready,.response,.error,.data,','.ready(),.response(),.error(),.data(),')
    code=prior+'\n'+code.replace('// INSERT_RECEIPT',receipt)
    code+="""
 wire [12:0] old_addr;
 bit [7:0] old_q;
 wire old_ok;
 always @(posedge clk)old_q<=mem[old_addr];
 bit tap_ce,hold_core,uploading1377,active,fetch_owned,owned,release_frame,initialized=1;
 bit [8:0] scanline,cycle;
 wire [8:0] dot=cycle;
 wire [1:0] eligible;
 """+use+"""
 for(genvar i=0;i<2;i++)begin: path
   wire snapshot_ready=i?can_start:old_ok;
   wire ppu_ce=tap_ce && GATE;
   wire start=FRAME;
   assign eligible[i]=BEGIN_EXPR;
 end
 task automatic trial(input int num,input int remaining,input bit one);
   reset=1;tick();reset=0;#0;await_ready(4097);admit();
   case(num)
   STORES
   endcase
   if(!dut.held || !old.held || can_start || old_ok)$fatal(1,"leased");
   close_reader();
   repeat(remaining)tick();
   scanline=7;cycle=257;tap_ce=1;#0;
   if(eligible[0] !== (remaining>=4097) ||
      eligible[1] !== (remaining>=(one?129:4097)))$fatal(1,"end %d %d %b",num,remaining,eligible);
   if(eligible[1])for(int j=0;j<4096;j++)
      if(dut.shadow[j]!==mem[j])$fatal(1,"stale %d",j);
   hold_core=1;#0;if(eligible)$fatal(1,"hold");hold_core=0;
   uploading1377=1;#0;if(eligible)$fatal(1,"upload");uploading1377=0;
   fetch_owned=1;#0;if(eligible)$fatal(1,"fetch");fetch_owned=0;
   cycle=258;#0;if(eligible)$fatal(1,"missed edge");tap_ce=0;
 endtask
 initial begin
   for(int j=0;j<4096;j++)mem[j]=j[7:0]^8'hac;
   TRIALS
   $display("PASS gate1387 7:257 old/new 5 traces x 5 reader offsets");
   $finish;
 end
endmodule
"""
    cases=[];calls=[]
    for n,(a,b) in enumerate([(1860,1862),(2108,2110),(3316,3318),(3318,3320),(3336,3338)]):
        stores=[(addr,v) for f,addr,v,*_ in writes if a<=f<b]
        one=int(len({addr>>7 for addr,v in stores})==1)
        assert one==(n<4)
        cases.append(f'{n}:begin '+' '.join(f'store_addr={addr};store_data={v};changed=1;tick();changed=0;' for addr,v in stores)+' end')
        calls.extend(f'trial({n},{delta},{one});' for delta in (128,129,1000,4096,4097))
    code=code.replace('STORES','\n'.join(cases)).replace('TRIALS','\n'.join(calls))
    code=code.replace('GATE;',live.split('.ppu_ce(tap_ce && ')[1].split('),.rom_fault')[0]+';')
    code=code.replace('FRAME;',frame.split('wire start=')[1].split(';')[0]+';')
    code=code.replace('BEGIN_EXPR;',frame.split('assign capture_begin=')[1].split(';')[0]+';')
    spi.run('gate',src,'repair1387',code,'nes_chr_snapshot',OUT=root)
