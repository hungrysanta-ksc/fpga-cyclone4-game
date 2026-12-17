// SPDX-License-Identifier: MIT
// The collector owns both write and rank-forwarding ports before seal.
// After seal the exporter can still issue query 2 every cycle. A matching
// index is multicast; a different index retries without advancing the slot.
module nes_obj1209(
 input wire clk,reset,stop,capture_begin,owned,valid,release_request,source_free,fault,
 input wire shared_req,input wire [6:0] shared_index,
 input wire querying,input wire [6:0] query_index,
 output wire [6:0] read_index,output wire shared_grant,release_frame
);
 reg pending,armed;
 // Break the path from release through start and the journal fault logic.
 // A stopped/failed job never acquires the next generation's object port.
 always @(posedge clk)begin
   if(reset || stop || release_frame || fault)armed<=0;
   else if(capture_begin)armed<=1;
 end
 wire hold_source=armed && owned && valid && !source_free && !stop && !reset;
 assign release_frame=(release_request || pending) && !hold_source;
 always @(posedge clk)begin
   if(reset || stop || release_frame)pending<=0;
   else if(release_request)pending<=1;
 end
 assign shared_grant=shared_req && hold_source && (!querying || shared_index==query_index);
 assign read_index=shared_req && !querying ? shared_index : query_index;
endmodule
