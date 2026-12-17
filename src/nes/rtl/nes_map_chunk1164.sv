// SPDX-License-Identifier: MIT
// Bounded MMC3 map producer. The caller holds both map snapshots and the
// independently built reference stable through publish or cancellation.
module nes_map_chunk1164 #(
 parameter WORDS=768, REFERENCE_BYTES=132
)(
 input wire clk, reset, stop, start, context_valid,
 input wire [15:0] epoch, previous_generation, generation,
 input wire target_bank,
 output reg [9:0] map_index,
 input wire pair_valid,
 input wire [15:0] previous_word, current_word,
 output reg [10:0] reference_index,
 input wire [7:0] reference_byte,
 input wire reference_valid,
 output wire begin_valid, output wire [11:0] length,
 input wire begin_ready,
 output reg byte_valid, output reg [7:0] byte_data,
 input wire byte_ready,
 output wire seal, output reg complete, reg_error
);
 localparam IDLE=0, COUNT=1, BEGIN_CHUNK=2, HEADER=3, TAG_SCAN=4,
            TAG_CLOSE=5, TAG_LO=6, TAG_HI=7, VALUE_SCAN=8, VALUE_HI=9,
            EXPECT=10, SEAL=11, DONE=12;
 reg [3:0] state;
 reg [15:0] held_epoch, held_previous, held_generation;
 reg held_bank;
 reg [3:0] header_index;
 reg [9:0] changed, spans, first;
 reg [5:0] run_words;
 reg [15:0] tag, value_hold, header_word;
 wire active=!reset&&!stop&&context_valid&&!reg_error;
 wire dirty=previous_word!=current_word;
 wire last=map_index==WORDS-1;
 wire [11:0] candidate_bytes=12'd8+{1'b0,spans,1'b0}+{1'b0,changed,1'b0};
 assign begin_valid=active&&state==BEGIN_CHUNK&&candidate_bytes==REFERENCE_BYTES&&candidate_bytes<=1024;
 assign length=candidate_bytes+REFERENCE_BYTES;
 assign seal=active&&state==SEAL;

 always @* begin
  case(header_index[3:1])
   0:header_word=held_epoch;
   1:header_word=held_previous;
   2:header_word=held_generation;
   default:header_word={held_bank,5'd0,spans};
  endcase
  byte_valid=0;
  byte_data=0;
  if(active)case(state)
   HEADER:begin byte_valid=1;byte_data=header_index[0]?header_word[15:8]:header_word[7:0];end
   TAG_LO:begin byte_valid=1;byte_data=tag[7:0];end
   TAG_HI:begin byte_valid=1;byte_data=tag[15:8];end
   VALUE_SCAN:begin byte_valid=pair_valid&&dirty;byte_data=current_word[7:0];end
   VALUE_HI:begin byte_valid=1;byte_data=value_hold[15:8];end
   EXPECT:begin byte_valid=reference_valid;byte_data=reference_byte;end
   default:;
  endcase
 end

 always @(posedge clk) begin
  if(reset||stop)begin
   state<=IDLE;reg_error<=0;complete<=0;map_index<=0;reference_index<=0;
   held_epoch<=0;held_previous<=0;held_generation<=0;held_bank<=0;
   changed<=0;spans<=0;first<=0;run_words<=0;tag<=0;value_hold<=0;header_index<=0;
  end else begin
   complete<=0;
   if(!context_valid && state!=IDLE && state!=DONE)reg_error<=1;
   if(active)case(state)
    IDLE:if(start)begin
     held_epoch<=epoch;held_previous<=previous_generation;held_generation<=generation;held_bank<=target_bank;
     map_index<=0;header_index<=0;reference_index<=0;changed<=0;spans<=0;run_words<=0;state<=COUNT;
    end
    COUNT:if(pair_valid)begin
     if(dirty)begin
      changed<=changed+1'b1;
      if(run_words==0)spans<=spans+1'b1;
      if(run_words==63)reg_error<=1;
      else run_words<=run_words+1'b1;
     end else run_words<=0;
     if(last)begin state<=BEGIN_CHUNK;map_index<=0;run_words<=0;end
     else map_index<=map_index+1'b1;
    end
    BEGIN_CHUNK:begin
     if(candidate_bytes!=REFERENCE_BYTES || candidate_bytes>1024)reg_error<=1;
     else if(begin_ready)state<=HEADER;
    end
    HEADER:if(byte_ready)begin
     if(header_index==7)state<=TAG_SCAN;
     else header_index<=header_index+1'b1;
    end
    TAG_SCAN:if(pair_valid)begin
     if(dirty)begin
      if(run_words==0)first<=map_index;
      if(run_words==63)reg_error<=1;
      else run_words<=run_words+1'b1;
      if(last)state<=TAG_CLOSE;
      else map_index<=map_index+1'b1;
     end else if(run_words!=0)state<=TAG_CLOSE;
     else if(last)begin map_index<=0;state<=VALUE_SCAN;end
     else map_index<=map_index+1'b1;
    end
    TAG_CLOSE:begin tag<={run_words,first};run_words<=0;state<=TAG_LO;end
    TAG_LO:if(byte_ready)state<=TAG_HI;
    TAG_HI:if(byte_ready)begin
     if(last)begin map_index<=0;state<=VALUE_SCAN;end
     else begin map_index<=map_index+1'b1;state<=TAG_SCAN;end
    end
    VALUE_SCAN:if(pair_valid)begin
     if(!dirty)begin
      if(last)state<=EXPECT;
      else map_index<=map_index+1'b1;
     end else if(byte_ready)begin value_hold<=current_word;state<=VALUE_HI;end
    end
    VALUE_HI:if(byte_ready)begin
     if(last)state<=EXPECT;
     else begin map_index<=map_index+1'b1;state<=VALUE_SCAN;end
    end
    EXPECT:if(reference_valid&&byte_ready)begin
     if(reference_index==REFERENCE_BYTES-1)state<=SEAL;
     else reference_index<=reference_index+1'b1;
    end
    SEAL:begin complete<=1;state<=DONE;end
    DONE:if(!start)state<=IDLE;
    default:reg_error<=1;
   endcase
  end
 end
endmodule
