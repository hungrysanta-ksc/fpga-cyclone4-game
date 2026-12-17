// SPDX-License-Identifier: MIT
// A checked SEAL retires a cold export only. Direct mode still needs the
// window's own read coverage and display fence. No ACK crosses a STOP.
module nes_cold1246(
 input wire host_clk,host_reset,clk,reset,stop,abandon_hold,
 input wire retired,input wire [7:0] op,input wire [15:0] generation,
 input wire permitted,output reg cold,output wire commit,
 output wire [15:0] owner,output reg overflow
);
 (* async_reg="true" *) reg [1:0] abandoned;
 always @(posedge clk)begin
   if(reset)begin abandoned<=0;cold<=0;end
   else begin
     abandoned<={abandoned[0],abandon_hold};
     if(abandoned[1])cold<=1;
   end
 end
 wire flush=reset||stop;
 wire send=retired && op==3;
 wire accept,valid;
 always @(posedge host_clk or posedge host_reset)
   if(host_reset)overflow<=0;
   else if(!abandon_hold && send && !accept)overflow<=1;
 // Feed the returned generation to the existing lease comparator. A
 // mismatch causes a sticky fault there, never replacement of the owner.
 assign commit=valid && permitted && cold && !flush;
 nes_native_mailbox165 #(.WIDTH(16)) receipt(
   .src_clk(host_clk),.dst_clk(clk),.reset(flush),.src_valid(send),
   .src_ready(accept),.src_data(generation),.dst_valid(valid),
   .dst_ready(commit || !cold),.dst_data(owner));
endmodule
