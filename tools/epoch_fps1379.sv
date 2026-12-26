// SPDX-License-Identifier: MIT
module epoch1379;
 bit mem,clk,reset,local_rst,launch;
 wire ready,busy,rom;
 wire [31:0] epoch;
 always #3 mem=!mem;
 always #7 clk=!clk;
 nes_source_epoch207 dut(.mx_small(1'b0),.mem_clk(mem),.nes_clk(clk),.reset,.local_reset(local_rst),
 .load_begin(launch),.load_valid(1'b0),.loaded(1'b1),.run_enable(1'b1),.loader_fault(1'b0),
 .loaded_bytes(20'hc0000),.source_ready(ready),.source_is_rom(rom),.source_writing(busy),.live_epoch(epoch));
 initial begin
   reset=1;local_rst=1;#40;reset=0;local_rst=0;
   for(integer n=1;n<=65536;n++) begin
     @(negedge mem);launch=1;#1;if(ready!==0||busy!==1)$fatal(1,"admit while changing");
     @(negedge mem);launch=0;
     repeat(9)@(negedge clk);
     if(n<=65535)begin
       if(!ready || !rom || busy || epoch!==(n^(n>>1)))$fatal(1,"id %d",n);
     end else if(ready!==0 || !busy || epoch!==32768)$fatal(1,"wrap");
     if(n==311 || n==65536)begin
       local_rst=1;#20;local_rst=0;repeat(9)@(negedge clk);
       if(ready!==(n==311))$fatal(1,"stop");
     end
   end
   reset=1;local_rst=1;#40;reset=0;local_rst=0;repeat(9)@(negedge clk);
   if(!ready || epoch!==0)$fatal(1,"cold reset");
   $display("PASS epoch1379 all Gray IDs plus exhaustion STOP and reset");$finish;
 end
endmodule
