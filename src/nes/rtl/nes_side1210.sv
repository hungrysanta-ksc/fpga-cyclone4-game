// SPDX-License-Identifier: MIT
// Logical words 0..127 are tile requests, 128..255 are OAM.
// The pending word is not a receipt. Cancellation drops it before RAM WE.
module nes_side1210(
 input wire clk,reset,issue,obj_put,
 input wire [6:0] plan_index,oam_index,
 input wire [31:0] descriptor,oam,input wire [7:0] read_index,
 output reg [31:0] data,output wire blocked,collision
);
 (* ramstyle="M9K" *) reg [31:0] storage[0:255];
 reg pending;
 reg [6:0] saved_index;
 reg [31:0] saved;
 assign blocked=pending;
 assign collision=pending && (issue || obj_put);
 wire write_enable=!reset && !collision && (pending || issue || obj_put);
 wire [7:0] write_index=pending ? {1'b1,saved_index} :
                        issue ? {1'b0,plan_index} : {1'b1,oam_index};
 wire [31:0] write_value=pending ? saved : issue ? descriptor : oam;
 always @(posedge clk)begin
   if(reset || collision)pending<=0;
   else pending<=issue && obj_put;
   if(issue && obj_put)begin saved_index<=oam_index;saved<=oam;end
   if(write_enable)storage[write_index]<=write_value;
   data<=storage[read_index];
 end
endmodule
