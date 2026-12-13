// SPDX-License-Identifier: MIT
// One generation of immutable CHR. The PPU has already checked the physical
// pair tag. Cache both planes from that same response, never two unrelated
// strobes. A missed insertion only costs a normal qualified ROM read.
module nes_rows1221(
 input wire clk,reset,stop,start,seal,sample,
 input wire [15:0] capture_gen,generation,
 input wire [17:0] sample_addr,query_addr,
 input wire [15:0] planes,
 input wire request,back_ready,
 output wire back_request,hit,reply,
 output reg [15:0] data
);
 localparam WAIT_START=0,CLEAR=1,IDLE=2,INDEX=3,TEST=4,HIT=5,REPLY=6,MISS=7;
 reg [2:0] state;
 (* ramstyle="M9K" *) reg [28:0] dir[0:255];
 (* ramstyle="M9K" *) reg [15:0] pixels[0:1023];
 reg [28:0] entry;
 reg [7:0] pos,used;
 reg [3:0] depth;
 reg [15:0] ticket,held;
 reg [13:0] key;
 reg [2:0] row;
 reg fetching,closed;
 wire live=!(reset||stop||start);
 wire vacant=entry[7:0]==0;
 wire match_key=key==entry[28:15];
 wire [7:0] bitrow=8'd1<<row;
 wire [6:0] slot=vacant ? used[6:0] : entry[14:8];
 wire put=live && state==TEST && !fetching && (vacant ? !used[7] : match_key);
 assign hit=live && state==HIT;
 assign reply=live && state==REPLY;
 assign back_request=live && state==MISS && request;
 always @(posedge clk)begin
   entry<=dir[pos];
   if(state==CLEAR)dir[pos]<=0;
   else if(put)dir[pos]<={key,slot,entry[7:0]|bitrow};
   if(put)pixels[{slot,row}]<=held;
   data<=pixels[{slot,row}];
 end
 always @(posedge clk)begin
   if(reset||stop)begin
     state<=WAIT_START;
     closed<=0;
   end else if(start)begin
     state<=CLEAR;closed<=0;pos<=0;used<=0;ticket<=capture_gen;
   end else begin
     if(seal)closed<=1;
     case(state)
       WAIT_START:begin end
       CLEAR:begin
         pos<=pos+1'b1;
         if(&pos)state<=IDLE;
       end
       IDLE:begin
         // During capture the generator may already be holding its first
         // query. Its deadline counter excludes backpressure in FETCH.
         if(closed ? request : sample)begin
           fetching<=closed;
           key<=closed ? query_addr[17:4] : sample_addr[17:4];
           pos<=closed ? query_addr[11:4] : sample_addr[11:4];
           row<=closed ? query_addr[2:0] : sample_addr[2:0];
           held<=planes;depth<=0;
           state<=closed && (ticket!=generation || query_addr[3]) ? MISS : INDEX;
         end
       end
       INDEX:state<=TEST;
       TEST:begin
         if(vacant || match_key || &depth)begin
           if(put && vacant)used<=used+1'b1;
           if(!fetching)state<=IDLE;
           else if(match_key && |(entry[7:0]&bitrow))state<=HIT;
           else state<=MISS;
         end else begin
           pos<=pos+1'b1;depth<=depth+1'b1;state<=INDEX;
         end
       end
       HIT:state<=request ? REPLY : IDLE;
       REPLY:state<=IDLE;
       MISS:if(back_ready || !request)state<=IDLE;
     endcase
   end
 end
endmodule
