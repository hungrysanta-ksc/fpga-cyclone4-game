// SPDX-License-Identifier: MIT
// Drain each committed compact row into banked external scratch. The original
// collector never waits for the checker or this queue. An overrun rejects delta.
module nes_row_spool1189(
 input wire raw_clk,clk,reset,begin_frame,input wire [15:0] next_gen,input wire capture_done,input wire [5:0] capture_groups,
 input wire group_we,input wire [4:0] group_addr,input wire [5:0] column,
 input wire cell_we,input wire [10:0] cell_addr,input wire [15:0] cell_word,
 output wire write_req,input wire write_done,output wire [15:0] write_addr,output wire [7:0] write_data,
 input wire [15:0] inspect_gen,input wire [5:0] groups,input wire [4:0] inspect_group,
 output wire [5:0] first_col,output wire complete,failed,output wire collision);
 reg [15:0] current_gen,held_gen;
 reg [4:0] held_group;reg [5:0] held_col,lane;reg [10:0] base;
 reg [5:0] captured_rows;
 reg receiving,req,ack,overrun;
 (* async_reg="true" *) reg [1:0] ack_sync,req_sync,error_sync;
 reg [15:0] row[0:32];
 always @(posedge raw_clk or posedge reset)begin
   if(reset)begin ack_sync<=0;req<=0;receiving<=0;overrun<=0;current_gen<=0;captured_rows<=0;end
   else begin
     ack_sync<={ack_sync[0],ack};
     if(begin_frame)begin current_gen<=next_gen;captured_rows<=0;if(receiving)overrun<=1;end
     if(capture_done && (receiving || captured_rows!=capture_groups))overrun<=1;
     if(cell_we && !receiving)overrun<=1;
     if(group_we)begin
       if({1'b0,group_addr}!=captured_rows)overrun<=1;
       if(receiving || req!=ack_sync[1])overrun<=1;
       else begin held_gen<=current_gen;held_group<=group_addr;held_col<=column;
         base<={group_addr,5'd0}+group_addr;receiving<=1;lane<=0;end
     end
     if(cell_we && receiving)begin
       if(cell_addr!=base+lane)overrun<=1;
       if(lane==32)begin receiving<=0;req<=!req;captured_rows<=captured_rows+1'b1;end
       else lane<=lane+1'b1;
     end
   end
 end
 always @(posedge raw_clk)if(cell_we && receiving && !reset)row[lane]<=cell_word;
 reg setup;
 reg [6:0] pos;
 reg [15:0] word_q,last_gen[0:1];
 reg [5:0] rows_done[0:1],columns[0:63];
 reg order_error;
 wire bank=held_gen[0];
 always @(posedge clk) word_q<=row[pos[6:1]];
 assign write_req=req_sync[1]!=ack && !setup && !reset;
 assign write_addr={3'b110,bank,(base+{5'd0,pos[6:1]}),pos[0]};
 assign write_data=pos[0]?word_q[15:8]:word_q[7:0];
 assign collision=write_req && bank==inspect_gen[0] && held_gen!=inspect_gen;
 assign failed=error_sync[1] || order_error;
 assign complete=!failed && groups!=0 && last_gen[inspect_gen[0]]==inspect_gen &&
                 rows_done[inspect_gen[0]]==groups && !collision;
 assign first_col=columns[{inspect_gen[0],inspect_group}];
 // A setup cycle is required after advancing to the next synchronous row word.
 always @(posedge clk or posedge reset)begin
   if(reset)begin req_sync<=0;error_sync<=0;ack<=0;pos<=0;order_error<=0;
     rows_done[0]<=0;rows_done[1]<=0;last_gen[0]<=0;last_gen[1]<=0;setup<=0;end
   else begin
     req_sync<={req_sync[0],req};error_sync<={error_sync[0],overrun};
     setup<=write_done && pos[0];
     if(write_done)begin
       if(pos==65)begin
         if(held_group!=0 && (last_gen[bank]!=held_gen || rows_done[bank]!={1'b0,held_group}))order_error<=1;
         columns[{bank,held_group}]<=held_col;last_gen[bank]<=held_gen;
         rows_done[bank]<={1'b0,held_group}+6'd1;pos<=0;ack<=req_sync[1];
       end else pos<=pos+1'b1;
     end
   end
 end
endmodule
