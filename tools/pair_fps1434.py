# SPDX-License-Identifier: MIT
"""M5U receipt boundaries, both lease phases and SPI pin tests."""
import json
import test_fps1431 as lease
from prepare_fps1434 import OUT, RTL, TREE

TB=r'''
module pairs1434;
 bit clk,reset=1,changed,start,collecting,discard,retire;
 bit [5:0] changed_group;
 bit [15:0] start_gen,retire_gen;
 wire fine_receipt,can_start,conflict;
 wire [7:0] clean_pages;
 always #5 clk=!clk;
 nes_chr_snapshot dut(.clk,.reset,.changed,.start,.collecting,.discard,.retire,
    .changed_group,.fine_receipt,.can_start,.conflict,.clean_pages,.start_gen,.retire_gen,
    .cancel(1'b0),.read_req(1'b0),.scan_data(8'd0),.read_addr(18'd0),.read_gen(16'd0),.ram_q(8'd0));
 task tick; begin @(negedge clk); end endtask
 task edit_tile(input integer g);begin
   changed_group=g;changed=1;tick();changed=0;
 end endtask
 task take(input bit fine,input integer val);begin
   while(!can_start)tick();
   start_gen=start_gen+1;start=1;tick();start=0;
   if(fine_receipt!==fine || clean_pages!==val[7:0] || can_start)
     $fatal(1,"receipt gen=%0d got=%d/%d expected=%d/%d",start_gen,fine_receipt,clean_pages,fine,val);
 end endtask
 task done;begin retire_gen=start_gen;retire=1;tick();retire=0;end endtask
 initial begin
   tick();reset=0;take(0,0);done();
   edit_tile(57);take(1,57);done();
   edit_tile(57);edit_tile(58);edit_tile(57);edit_tile(58);take(1,121);
   retire_gen=start_gen-1;retire=1;tick();retire=0;
   if(can_start)$fatal(1,"stale retire");
   collecting=1;edit_tile(57);if(!conflict)$fatal(1,"conflict");
   collecting=0;discard=1;tick();discard=0;
   edit_tile(58);take(0,127);done();
   edit_tile(58);edit_tile(57);take(0,127);done();
   edit_tile(57);edit_tile(59);take(0,127);done();
   edit_tile(55);edit_tile(56);edit_tile(57);take(0,63);done();
   edit_tile(55);edit_tile(56);take(1,119);done();
   edit_tile(62);edit_tile(63);take(1,126);done();
   edit_tile(63);edit_tile(0);take(0,126);done();
   take(0,255);changed=1;changed_group=0;done();changed=0;
   edit_tile(1);take(1,64);done();
   $display("PASS adjacent 12 receipts");$finish;
 end
 initial begin #4000000;$fatal(1,"timeout");end
endmodule
'''


def main():
    lease.RTL=RTL
    lease.OUT=OUT
    log=lease.lease.simulate('adjacent',RTL/TREE,'pairs1434',TB,'nes_chr_snapshot',OUT=RTL)
    assert 'PASS adjacent 12 receipts' in log
    for phase in (1,2):
        for steady in (False,True):
            lease.ownership(phase,False,steady)
    lease.check('spi')
    (RTL/'leases.json').write_text(json.dumps(dict(receipts=12,phases=[1,2],steady=True,dirty=True))+'\n')


if __name__=='__main__':
    main()
