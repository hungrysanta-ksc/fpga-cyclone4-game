// SPDX-License-Identifier: MIT
// Cross the native input clock boundary in order. Map records have implicit
// consecutive indices and frame identity from HEADER, all other records are literal.
module nes_native_queue1190 #(parameter A=11)(
 input wire src_clk,dst_clk,reset,src_valid,output wire src_ready,input wire [95:0] src_data,
 output reg dst_valid,input wire dst_ready,output reg [95:0] dst_data);
 wire wr_reset,rd_reset;
 nes_domain_reset124 wreset(.clk(src_clk),.raw_reset(reset),.reset(wr_reset));
 nes_domain_reset124 rreset(.clk(dst_clk),.raw_reset(reset),.reset(rd_reset));
 reg [A:0] wr,rd,wgray,rgray;
 (* async_reg="true" *) reg [A:0] rs1,rs2,ws1,ws2;
 wire full=wgray=={~rs2[A:A-1],rs2[A-2:0]};
 wire empty=rgray==ws2;
 reg [2:0] remaining;
 reg [79:0] tail;
 wire map=src_data[95:93]==0;
 wire push=!wr_reset && !full && (remaining!=0 || src_valid);
 assign src_ready=!wr_reset && !full && remaining==0;
 wire [17:0] word_in=remaining!=0 ? {2'b00,tail[79:64]} :
                        map ? {1'b1,src_data[63],src_data[15:0]} : {2'b00,src_data[95:80]};
 (* ramstyle="M9K, no_rw_check" *) reg [17:0] words[0:(1<<A)-1];
 always @(posedge src_clk)if(push)words[wr[A-1:0]]<=word_in;
 wire [A:0] next_wr=wr+1'b1,next_rd=rd+1'b1;
 always @(posedge src_clk or posedge wr_reset)begin
   if(wr_reset)begin wr<=0;wgray<=0;rs1<=0;rs2<=0;remaining<=0;end
   else begin
     rs1<=rgray;rs2<=rs1;
     if(push)begin
       wr<=next_wr;wgray<=next_wr^(next_wr>>1);
       if(remaining!=0)begin tail<={tail[63:0],16'd0};remaining<=remaining-1'b1;end
       else if(!map)begin tail<=src_data[79:0];remaining<=5;end
     end
   end
 end
 reg pending;
 wire pop=!rd_reset && !empty && !pending && (!dst_valid || dst_ready);
 reg [17:0] q;
 always @(posedge dst_clk)if(pop)q<=words[rd[A-1:0]];
 reg [79:0] literal;
 reg [2:0] part;
 reg [15:0] generation;
 reg [12:0] index_in_map;
 wire [95:0] record={literal,q[15:0]};
 always @(posedge dst_clk or posedge rd_reset)begin
   if(rd_reset)begin rd<=0;rgray<=0;ws1<=0;ws2<=0;dst_valid<=0;pending<=0;part<=0;generation<=0;index_in_map<=0;end
   else begin
     ws1<=wgray;ws2<=ws1;pending<=pop;
     if(dst_ready)dst_valid<=0;
     if(pop)begin rd<=next_rd;rgray<=next_rd^(next_rd>>1);end
     if(pending)begin
       if(q[17])begin
         dst_data<={3'd0,generation,index_in_map,q[16],47'd0,q[15:0]};dst_valid<=1;
         index_in_map<=index_in_map+1'b1;
       end else if(part==5)begin
         dst_data<=record;dst_valid<=1;part<=0;
         if(record[95:93]==7 && record[76:64]==0)begin generation<=record[92:77];index_in_map<=0;end
       end else begin literal<={literal[63:0],q[15:0]};part<=part+1'b1;end
     end
   end
 end
endmodule
