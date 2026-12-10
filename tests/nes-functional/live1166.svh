// SPDX-License-Identifier: MIT
// Source bytes from the executed M4 image, paced at 2.625 MHz SPI on 84 MHz.
// The E9 plan has already arrived when the first tile is released.
parameter integer ARM_DELAY=0;
reg [7:0] chr[0:131071],burst[0:291];
reg [7:0] real_mask=0,rx=0;
reg valid=0,last_byte=0,polled=0;
integer polls=0;
assign map_length=264;
nes_map_stream1166 map(
 .clk(host_clk),.reset(reset),.stop(stop),.start(start),
 .epoch(16'd37),.base_gen(16'd955),.generation(16'd957),.bank(1'b1),
 .valid(valid),.rx(rx),.last(last_byte),
 .begin_valid(map_begin),.begin_ready(map_begin_ready),.byte_valid(map_put),
 .byte_ready(map_byte_ready),.data(map_data),.seal(map_seal),
 .complete(map_complete),.fault(map_error));
initial begin
 wait(start);
 repeat(ARM_DELAY)@(negedge host_clk);
 for(int i=0;i<292;i++)begin
  repeat(256)@(negedge host_clk);
  rx=burst[i];valid=1;last_byte=i==291;
  @(posedge host_clk);#1;valid=0;
  if(STOP_CASE==2 && i==199)break;
 end
end
