// SPDX-License-Identifier: MIT
 wire ref_wait,ref_live,warm_map,release_request,query,hist_hit,hist_response;
 wire [12:0] e_index;
 wire [15:0] query_generation;
 wire [2:0] query_kind,patch_count;
 wire [63:0] hist_data;
 wire [3:0] export_error;
 wire cart_stop=stop;
 `include "sram1211_input.svh"
 nes_native_export203 #(.MAX_CYCLES(33554432)) exporter(
   .clk(clk),.reset(boot),.warm_map(warm_map),.cancel(stop),.early_capture(active),
   .enable(1'b1),.start_permitted(1'b1),.discard_permitted(1'b1),
   .frame_owned(owned),.geometry_valid(valid),.frame_generation(generation),
   .row_count(row_count),.object_count(object_count),.exception_count(exception_count),
   .group_count(group_count),.palette_count(palette_count),.patch_count(patch_count),
   .release_frame(release_request),.query(query),.query_kind(query_kind),.query_index(e_index),
   .query_generation(query_generation),.response(hist_response),.hit(hist_hit),.data(hist_data),
   .tx_valid(src_valid),.tx_ready(src_ready),.tx_data(src_data),.ack_valid(popped==pushed),
   .ack_accept(1'b1),.ack_generation(query_generation),.ack_ready(),
   .observe_state177(),.busy(),.error(export_error),.detached());
 always @(posedge clk)begin
   if(playing && tap_ce && scanline>=191 && scanline<=195)
     $fdisplay(logfd,"V %d %d %h %h %h %h %h %b %b %h %h",scanline,cycle,
       native_scroll_v,native_scroll_t,native_fine_x,native_chr_logical,ppumem_addr,
       native_bg_low,rom_ppu_valid,native_display_mask,console.core.cpu_addr);
   if(playing && export_error!=0)$fatal(1,"export error %h",export_error);
   if(dut.pending && (ready || covered || retire))$fatal(1,"partial");
 end
