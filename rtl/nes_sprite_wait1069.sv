// Metal Max switches MMC3 CHR banks while sprite fetches are active. At the
// last non-consuming master tick wait for the addressed byte, with a hard cap.
// The memory reader, timeout, STOP and independent sample-edge checks keep running.
module nes_sprite_wait1069(
 input wire clk,reset,eligible,response_valid,
 output wire hold
);
 reg [3:0] waited;
 assign hold = eligible && !response_valid && !(&waited);
 always @(posedge clk) begin
   if(reset || !eligible || response_valid)waited<=0;
   else if(hold)waited<=waited+1'b1;
 end
endmodule
