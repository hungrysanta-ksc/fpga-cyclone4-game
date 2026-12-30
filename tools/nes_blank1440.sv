// SPDX-License-Identifier: MIT
// Mirror writer owns a sequential stream of complete, tile-aligned blocks.
// A tile is visible only in a sealed snapshot. Writes during a lease
// invalidate that capture or dirty the next one in the snapshot controller.
// Every entry is rebuilt before the first lease after reset.
module nes_blank_index1440 #(parameter AW=16)(
 input wire clk,copy_byte,input wire [AW-1:0] offset,
 input wire [7:0] value,input wire [AW-5:0] lookup,
 output reg blank);
 (* ramstyle="M9K" *) reg flags[0:(1<<(AW-4))-1];
 reg prefix;
 wire zero_byte=(value==0);
 always @(posedge clk)begin
   if(copy_byte)begin
     prefix<=zero_byte && (offset[3:0]==0 || prefix);
     if(&offset[3:0])flags[offset[AW-1:4]]<=prefix && zero_byte;
   end
   blank<=flags[lookup];
 end
endmodule

// Use a real, checked tile from this capture. Preserve the original
// physical address in the PPU, plane pairing and required-tile checks.
module nes_blank_bg1440(
 input wire clk,clear,valid,blank,input wire [63:0] fetch,
 output wire [63:0] compact_event);
 reg have;
 reg [13:0] representative;
 wire eligible=valid && blank && !fetch[49] && !fetch[56] && !fetch[61];
 always @(posedge clk)
   if(clear)have<=0;
   else if(eligible && !have)begin
     representative<={fetch[63],fetch[12:0]};
     have<=1;
   end
 assign compact_event=eligible && have ?
   {representative[13],fetch[62:13],representative[12:0]} : fetch;
endmodule
