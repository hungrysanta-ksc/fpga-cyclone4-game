// SPDX-License-Identifier: MIT
// Local, immutable CHR only. Prefix status is live; payload is synchronous.
// The tile RAM is not the palette/OAM tail. Read coverage gates display ACK.
module nes_local1220(
 input wire clk,reset,stop,allow,ref_wait,ref_live,display_ack,retire_permitted,
 input wire [31:0] ref_word,input wire [15:0] ref_gen,gen,
 output wire ref_req,output wire [6:0] ref_idx,
 output wire plan_valid,input wire plan_ready,tile_done,
 output wire [1:0] kind,output wire [9:0] slot,output wire [13:0] tag,
 output wire [7:0] mask,output wire [47:0] rows,
 input wire tv,input wire [7:0] pixels,input wire [4:0] ti,
 input wire [23:0] address,input wire read_n,write_n,
 output wire [7:0] data,output wire hit,ready,covered,retire,
 output reg fault
);
 localparam IDLE=0,SCAN=1,LATCH=2,OFFER=3,STREAM=4,FROZEN=5,WAIT_COMMIT=6;
 reg [2:0] state;
 reg [7:0] index;
 reg [15:0] owner;
 reg [29:0] payload;
 reg zero;
 reg [11:0] written,taken;
 reg reading,serving;
 (* ramstyle="M9K" *) reg [7:0] staging[0:2047];
 reg [7:0] datum;
 wire live=!reset && !stop && !fault;
 wire owned=live && ref_live && allow && gen==ref_gen;
 wire more=!index[7] && ref_word[30];
 assign ref_idx=index[6:0];
 assign ref_req=owned && state==SCAN && more;
 assign plan_valid=owned && state==OFFER;
 assign kind={zero,payload[29]};
 assign slot={2'b0,payload[28:21]};
 assign tag={1'b0,payload[20:8]};
 assign mask=payload[7:0];
 assign rows=zero ? 48'd0 : 48'hff6b646d2240;
 assign ready=live && state==FROZEN && gen==owner;
 assign covered=ready && taken==written;
 assign retire=live && state==WAIT_COMMIT && retire_permitted && gen==owner;
 wire status=address==24'h00606e;
 wire region=address[23:11]==13'h854;
 wire read=region && !read_n && write_n;
 assign hit=live && !read_n && write_n && (status || (region && ready && (reading ? serving : !covered)));
 assign data=status ? {7'd0,ready} : datum;
 always @(posedge clk)begin
   if(owned && state==STREAM && tv && !written[11])
     staging[written[10:0]]<=pixels;
   datum<=staging[address[10:0]];
   if(reset || stop)begin
     state<=IDLE;fault<=0;reading<=0;written<=0;taken<=0;index<=0;
   end else if(!fault)begin
     reading<=read;
     if(!reading)serving<=ready && !covered;
     if(state!=IDLE && state!=WAIT_COMMIT && !display_ack && (!owned || gen!=owner))fault<=1;
     if(display_ack && !covered)fault<=1;
     if(tv && state!=STREAM)fault<=1;
     case(state)
       // Slot zero is unconditional. Prepare it while the first
       // dictionary lookup runs, even on a fully resident screen.
       IDLE:if(owned)begin
         owner<=gen;index<=0;written<=0;taken<=0;
         zero<=1;payload<=0;state<=OFFER;
       end
       SCAN:if(more)begin
         if(!ref_wait)state<=LATCH;
       end else if(ref_word[31])state<=FROZEN;
       LATCH:begin
         payload<=ref_word[29:0];zero<=0;
         index<=index+1'b1;state<=OFFER;
       end
       OFFER:if(plan_valid && plan_ready)state<=STREAM;
       STREAM:begin
         if(tv)begin
           if(written[11] || ti[3:0]!=written[3:0])fault<=1;
           written<=written+1'b1;
         end
         if(tile_done)state<=SCAN;
       end
       FROZEN:begin
         if(read && !reading && !covered)begin
           if(address[10:0]!=taken[10:0])fault<=1;
           else taken<=taken+1'b1;
         end
         if(display_ack)state<=WAIT_COMMIT;
       end
       WAIT_COMMIT:if(retire)state<=IDLE;
       default:fault<=1;
     endcase
   end
 end
endmodule
