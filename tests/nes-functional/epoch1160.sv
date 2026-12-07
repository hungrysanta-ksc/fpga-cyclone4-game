module epoch1160;
 bit mem_clk,nes_clk,reset=1,local_reset=1,load_begin;
 always #3 mem_clk=!mem_clk;
 always #11 nes_clk=!nes_clk;
 wire source_ready;
 wire [31:0] live_epoch;
 nes_source_epoch207 dut(.mem_clk(mem_clk),.nes_clk(nes_clk),.reset(reset),.local_reset(local_reset),
  .load_begin(load_begin),.load_valid(1'b0),.loaded(1'b1),.run_enable(1'b1),.loader_fault(1'b0),
  .loaded_bytes(21'h100000),.source_ready(source_ready),.live_epoch(live_epoch));
 initial begin
   repeat(4)@(negedge mem_clk);
   reset=0;local_reset=0;load_begin=1;
   @(negedge mem_clk);load_begin=0;
   repeat(10)@(negedge nes_clk);
   if(!source_ready || live_epoch!==1)$fatal(1,"first");
   @(negedge mem_clk);dut.serial=32'hfffffffd;load_begin=1;
   @(negedge mem_clk);if(dut.serial!==32'hfffffffe || dut.exhausted)$fatal;
   @(negedge mem_clk);load_begin=0;
   repeat(10)@(negedge nes_clk);
   if(dut.serial!==32'hffffffff || dut.exhausted || !source_ready || live_epoch!==32'h80000000)$fatal;
   @(negedge mem_clk);load_begin=1;repeat(2)@(negedge mem_clk);load_begin=0;
   repeat(10)@(negedge nes_clk);
   if(dut.serial!==32'hffffffff || !dut.exhausted || source_ready)$fatal(1,"wrap");
   reset=1;local_reset=1;repeat(2)@(negedge mem_clk);
   if(dut.exhausted || dut.serial!==0 || source_ready)$fatal(1,"reset");
   $display("PASS epoch first admission, terminal Gray ID, no wrap and reset");$finish;
 end
endmodule
