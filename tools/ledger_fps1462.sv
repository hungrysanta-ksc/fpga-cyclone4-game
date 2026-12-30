// SPDX-License-Identifier: MIT
module ledger_tb;
 bit clk,reset=1,start,retire,discard,changed;
 bit [6:0] group_id;
 wire available,fine;
 wire [7:0] clean;
 always #5 clk=!clk;
 nes_chr_snapshot s(.clk(clk),.reset(reset),.changed(changed),.changed_group(group_id),
   .start(start),.collecting(1'b0),.discard(discard),.retire(retire),.start_gen(16'hffa),
   .retire_gen(16'hffa),.can_start(available),.clean_pages(clean),.fine_receipt(fine),
   .scan_data(8'h55),.bg_lookup(9'd0),.read_req(1'b0),.read_addr(18'd0),.read_gen(16'd0),
   .ram_q(8'd0),.cancel(1'b0));
 task automatic tick; @(negedge clk); endtask
 task automatic capture(input bit [7:0] mask);
   while(!available)tick();
   start=1;tick();start=0;
   if(!s.held || fine!==0 || clean!==mask)$fatal(1,"mask %h expected %h",clean,mask);
 endtask
 initial begin #5000000;$fatal(1,"timeout"); end
 initial begin
   repeat(3)tick();reset=0;
   capture(0);
   // Writes in the held interval and on the release edge must both propagate.
   changed=1;group_id=7'h10;tick();group_id=7'h50;retire=1;tick();
   changed=0;retire=0;
   capture(8'hdd);
   discard=1;tick();discard=0;
   capture(0);
   retire=1;tick();retire=0;
   capture(8'hff);
   $display("PASS ledger discard full release overlap");$finish;
 end
endmodule
