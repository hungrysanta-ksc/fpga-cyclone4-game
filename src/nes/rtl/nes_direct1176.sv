// SPDX-License-Identifier: MIT
// Bounded direct page-pair reader. The owner holds both page images stable
// through seal. A request is sampled on one edge, its data on the next.
// Forward scan emits runs. Reverse scan independently reconstructs the
// check copy from fresh reads, without consuming forward tags or values.
module nes_direct1176 #(parameter ALLOW_EMPTY = 0) (
 input wire clk,reset,stop,start,owned,
 input wire [15:0] epoch,base_gen,generation,
 input wire bank,
 output wire scanning,request,output reg [9:0] index,
 input wire [15:0] previous_word,current_word,
 output wire begin_valid,input wire begin_ready,
 output wire byte_valid,input wire byte_ready,output wire [7:0] data,
 output wire [11:0] length,output wire seal,output reg complete,fault,
 output wire snapshot_word,empty_seal
);
 localparam IDLE=0,READ=1,SAMPLE=2,CHECK=3,CLAIM=4,SEND=5,SEAL=6,FLUSH=7;
 reg [2:0] state;
 reg [15:0] e,b,g;
 reg target,reverse;
 reg [5:0] n,r,ncheck,rcheck,span;
 reg [9:0] edge_index;
 // Tags and values share one synchronous RAM. A clean cell or the
 // page-end flush closes the span, so two writes never coincide.
 (* ramstyle="M9K" *) reg [15:0] mem[0:127];
 reg [15:0] payload;
 wire [5:0] cnt=reverse?ncheck:n;
 wire [5:0] runs=reverse?rcheck:r;
 wire [9:0] low_index=state==FLUSH?10'd0:index+1'b1;
 wire [15:0] closed_tag=reverse?{6'(edge_index-low_index+1'b1),low_index}:{span,edge_index};
 reg [7:0] pos;
 reg second;
 wire same=owned && e==epoch && b==base_gen && g==generation && target==bank;
 wire enabled=!reset&&!stop&&!fault&&same;
 wire modified=previous_word!=current_word;
 wire end_page=reverse ? index==0 : index==767;
 wire [7:0] half_bytes=8+2*(8'(n)+8'(r));
 assign length={3'd0,half_bytes,1'b0};
 assign scanning=enabled&&(state==READ||state==SAMPLE||state==FLUSH||state==CHECK);
 assign request=enabled&&state==READ;
 assign begin_valid=enabled&&state==CLAIM;
 assign byte_valid=enabled&&state==SEND;
 assign seal=enabled&&state==SEAL;
 assign snapshot_word=enabled && state==SAMPLE && !reverse;
 assign empty_seal=seal && n==0 && r==0;
 wire [6:0] slot=pos[7:1];
 // Request the next word one cycle before its low byte is consumed.
 wire [6:0] lookahead=slot+7'(byte_ready&&byte_valid&&pos[0]);
 wire [5:0] ordinal=6'(lookahead-4);
 wire [5:0] read_at=ordinal<r ? (second?rcheck-1'b1-ordinal:ordinal) :
    6'd24+(second?ncheck-1'b1-(ordinal-r):ordinal-r);
 wire store_value=state==SAMPLE&&modified&&cnt<38;
 wire store_tag=(state==FLUSH||(state==SAMPLE&&!modified))&&span!=0;
 wire [5:0] write_at=store_value?6'd24+cnt:runs-1'b1;
 always @(posedge clk)begin
  if(enabled&&(store_value||store_tag))
   mem[{reverse,write_at}]<=store_value?current_word:closed_tag;
  payload<=mem[{second,read_at}];
 end
 reg [15:0] word_out;
 always @* begin
  case(slot)
   0:word_out=e;
   1:word_out=b;
   2:word_out=g;
   3:word_out={target,9'd0,r};
   default:word_out=payload;
  endcase
 end
 assign data=pos[0]?word_out[15:8]:word_out[7:0];
 always @(posedge clk)begin
  if(reset||stop)begin
   state<=IDLE;fault<=0;complete<=0;index<=0;reverse<=0;
   n<=0;r<=0;ncheck<=0;rcheck<=0;pos<=0;second<=0;span<=0;
  end else begin
   complete<=0;
   if(fault||(state!=IDLE&&(!same||start)))begin
    fault<=1;state<=IDLE;
   end else case(state)
    IDLE:if(start)begin
     if(!owned||base_gen==generation)fault<=1;
     else begin
      e<=epoch;b<=base_gen;g<=generation;target<=bank;
      n<=0;r<=0;ncheck<=0;rcheck<=0;span<=0;index<=0;
      reverse<=0;pos<=0;second<=0;state<=READ;
     end
    end
    READ:state<=SAMPLE;
    SAMPLE:begin
     if(modified)begin
      if(span==0)edge_index<=index;
      span<=span+1'b1;
      if(cnt>=38||(span==0&&runs>=24))fault<=1;
      else if(reverse)begin
       ncheck<=ncheck+1'b1;
       if(span==0)rcheck<=rcheck+1'b1;
      end else begin
       n<=n+1'b1;
       if(span==0)r<=r+1'b1;
      end
     end else span<=0;
     if(end_page)state<=FLUSH;
     else begin index<=reverse?index-1'b1:index+1'b1;state<=READ;end
    end
    FLUSH:begin
     if(reverse)state<=CHECK;
     else begin reverse<=1;span<=0;state<=READ;end
    end
    CHECK:if(n!=ncheck||r!=rcheck||(!ALLOW_EMPTY && n==0))fault<=1;
          else state<=CLAIM;
    CLAIM:if(begin_ready)state<=SEND;
    SEND:if(byte_ready)begin
     if(pos==half_bytes-1)begin
      if(second)state<=SEAL;
      else begin second<=1;pos<=0;end
     end else pos<=pos+1'b1;
    end
    SEAL:begin complete<=1;state<=IDLE;end
    default:fault<=1;
   endcase
  end
 end
endmodule
