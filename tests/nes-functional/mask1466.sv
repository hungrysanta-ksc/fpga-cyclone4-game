// SPDX-License-Identifier: MIT
module mask1466;
 bit clk,reset,stop,valid,response;
 bit [7:0] mask;
 wire busy,ready,request,emit,done,fault;
 wire [17:0] address;
 wire [7:0] data;
 wire [4:0] index;
 always #5 clk=~clk;
 nes_tile205 #(.EXTERNAL_PLAN(1)) dut(
 .clk(clk),.reset(reset),.stop(stop),.lease_valid(1'b1),.lease_generation(16'd1),
 .plan_short(1'b0),.plan_valid(valid),.plan_ready(ready),.plan_kind(2'd0),
 .plan_generation(16'd1),.plan_slot(10'd1),.plan_tag(14'd7),.plan_rows(48'hff6b646d2240),
 .plan_mask(mask),.plan_alt_mask(8'b0),.plan_alt_tags(112'b0),
 .mem_idle(1'b1),.mem_ready(1'b1),.mem_request(request),.mem_address(address),
 .mem_response(response),.mem_error(1'b0),.response_address(address),
 .response_generation(16'd1),.from_rom(1'b0),.second_plane(8'hdd),.response_data(8'h80|address[7:0]),
 .out_valid(emit),.out_ready(1'b1),.out_data(data),.out_index(index),.busy(busy),.fault(fault),.done(done));
 always @(posedge clk)response<=request;
 integer i,j,n,reads;
 task issue(input [7:0] m);
 begin
  if(!ready)$fatal(1,"not ready");
  mask=m;valid=1;@(negedge clk);valid=0;
 end endtask
 initial begin
  reset=1;repeat(2)@(negedge clk);reset=0;@(negedge clk);
  for(i=1;i<256;i++)begin
   issue(i);n=0;reads=0;
   while(!done)begin
    if(fault)$fatal(1,"fault");
    if(request)reads++;
    if(emit)begin
      if(index!==n || data!==(mask[n/2]?(8'hf0|(n/2)|((n&1)<<3)):0))$fatal(1,"byte");
      n++;
    end
    @(negedge clk);
   end
   if(n!=16 || reads!=2*$countones(mask))$fatal(1,"count");
  end
  issue(254);repeat(6)@(negedge clk);stop=1;@(negedge clk);
  if(busy||emit||done)$fatal(1,"stop");
  stop=0;repeat(2)@(negedge clk);
  issue(0);if(!fault)$fatal(1,"empty mask accepted");
  $display("PASS 255 masks, STOP and empty");$finish;
 end
 initial #2000000 $fatal(1,"timeout");
endmodule
