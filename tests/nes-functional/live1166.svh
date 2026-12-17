// SPDX-License-Identifier: MIT
// Source bytes from the executed M4 image, paced at 2.625 MHz SPI on 84 MHz.
// The E9 plan has already arrived when the first tile is released.
parameter integer ARM_DELAY=0;
localparam integer STREAM_BYTES=GEN==956?80:292;
reg [7:0] chr[0:131071],burst[0:STREAM_BYTES-1];
reg [7:0] real_mask=0,rx=0;
reg valid=0,last_byte=0,polled=0;
integer polls=0;
assign map_length=2*HALF;
`ifdef EARLY1167
reg ingest=0,approved=0;
wire pending;
wire map_start=ingest;
assign map_begin=pending && approved;
`else
wire map_start=start;
wire pending;
assign map_begin=pending;
`endif
nes_map_stream1166 #(.VALUES(GEN==956?8:38),.RUNS(GEN==956?8:24)) map(
 .clk(host_clk),.reset(reset),.stop(stop),.start(map_start),
 .epoch(16'd37),.base_gen(GEN-16'd2),.generation(GEN),.bank(GEN[0]),
 .valid(valid),.rx(rx),.last(last_byte),
 .begin_valid(pending),.begin_ready(map_begin_ready),.byte_valid(map_put),
 .byte_ready(map_byte_ready),.data(map_data),.seal(map_seal),
 .complete(map_complete),.fault(map_error));
initial begin
`ifdef EARLY1167
 wait(!reset);
 @(negedge host_clk);ingest=1;
 @(negedge host_clk);ingest=0;
`else
 wait(start);
`endif
 repeat(ARM_DELAY)@(negedge host_clk);
 for(int i=0;i<STREAM_BYTES;i++)begin
  repeat(256)@(negedge host_clk);
  rx=burst[i];valid=1;last_byte=i==STREAM_BYTES-1;
  @(posedge host_clk);#1;valid=0;
  if(STOP_CASE==2 && i==199)break;
 end
`ifdef EARLY1167
 if(STOP_CASE!=2)begin
  if(!map.finished || map.claimed || map_put || ready)$fatal(1,"early window");
  // E9 is serialized after the map. Seal confirmation is a separate 4B receipt.
  repeat((GEN==956?95:103)*256)@(negedge host_clk);
  if(map.claimed || map_put || ready)$fatal(1,"premature publish");
  approved=1;
 end
`endif
end
