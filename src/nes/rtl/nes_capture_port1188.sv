// SPDX-License-Identifier: MIT
// One outstanding synchronous compact-RAM read. Address is stable until ack.
// The source side refuses an expired generation even if the RAM port is idle.
module nes_capture_port1188(
 input wire clk,raw_clk,reset,want,input wire [10:0] index,input wire [15:0] gen,
 output wire ready,output reg error,output reg [15:0] word,
 output wire borrow,output wire [10:0] borrowed_addr,input wire available,
 input wire alive,input wire [15:0] raw_gen,ram_q);
 reg request,ack,pending,issued,reading,rejected;
 reg [10:0] saved_addr;reg [15:0] saved_gen,reply;
 (* async_reg="true" *) reg [1:0] req_sync,ack_sync;
 assign borrowed_addr=saved_addr;
 wire fits=alive && raw_gen==saved_gen;
 assign borrow=req_sync[1]!=ack && !reading && fits && available && !reset;
 always @(posedge raw_clk or posedge reset)begin
   if(reset)begin req_sync<=0;ack<=0;reading<=0;rejected<=0;end
   else begin
     req_sync<={req_sync[0],request};
     if(reading)begin reply<=ram_q;rejected<=!fits;ack<=req_sync[1];reading<=0;end
     else if(req_sync[1]!=ack)begin
       if(!fits)begin rejected<=1;ack<=req_sync[1];end
       else if(borrow)reading<=1;
     end
   end
 end
 assign ready=issued && want && !reset;
 always @(posedge clk or posedge reset)begin
   if(reset)begin ack_sync<=0;request<=0;pending<=0;issued<=0;error<=0;end
   else begin
     ack_sync<={ack_sync[0],ack};
     if(pending && ack_sync[1]==request)begin
       pending<=0;word<=reply;error<=rejected;issued<=want;
     end else if(issued)issued<=0;
     else if(want && !pending)begin
       saved_addr<=index;saved_gen<=gen;request<=!request;pending<=1;
     end
   end
 end
endmodule
