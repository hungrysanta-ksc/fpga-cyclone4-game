// SPDX-License-Identifier: MIT
// One outstanding target-region lease. Take the read-only snapshot from
// the forward source scan. The independent reverse scan authorizes readback.
module nes_map_verify1182 #(parameter CHECK_BASE_FIRST=0) (
 input wire clk, reset, stop, owned, start, snapshot_word, area_seal, empty_seal,
 input wire [49:0] context_id, // epoch, acknowledged base, generation, bank, region
 input wire [9:0] source_index,
 input wire [15:0] source_word,
 input wire read_begin, byte_write,
 input wire [10:0] byte_offset,
 input wire [7:0] bus_data,
 output wire verified, rejected, base_checked
);
 localparam IDLE=0, LOAD=1, READY=2, READBACK=3, DRAIN=4, PASS=5, FAIL=6;
 reg [2:0] state;
 reg [49:0] lease;
 reg [10:0] cursor;
 reg pending, high_lane, base_pass;
 reg [7:0] actual;
 (* ramstyle="M9K" *) reg [15:0] words[0:767];
 reg [15:0] expected;
 // Source bank ownership ends at receipt. The separate retained snapshot
 // is owned until ACK/cancel; the scanner may visit the other region.
 wire current=owned && context_id[49:1]==lease[49:1];
 assign base_checked=CHECK_BASE_FIRST && base_pass && current && !stop && !reset;
 wire same_region=context_id[0]==lease[0];
 wire second_scan=start && state==READY && !same_region;

 wire mismatch=pending && actual!=(high_lane ? expected[15:8] : expected[7:0]);
 assign verified=state==PASS && !stop && current && same_region && !reset;
 assign rejected=state==FAIL || stop || !owned || (state!=IDLE && !current);
 always @(posedge clk) begin
  if(state==LOAD && current && !stop && !reset && snapshot_word && cursor<768 && source_index==cursor)
   words[source_index]<=source_word;
  if(state==READBACK && byte_write && cursor<1536)
   expected<=words[cursor[10:1]];
 end
 always @(posedge clk) begin
  if(reset || stop || !owned)begin
   state<=IDLE;cursor<=0;pending<=0;base_pass<=0;
  end else if(state!=IDLE && (!current || (start && !second_scan) || mismatch))begin
   state<=FAIL;pending<=0;
  end else begin
   pending<=0;
   case(state)
    IDLE:if(start)begin lease<=context_id;cursor<=0;base_pass<=0;state<=LOAD;end
    LOAD:if(!same_region || byte_write || read_begin)state<=FAIL;
         else if(snapshot_word)begin
          if(source_index!=cursor || cursor>=768 || empty_seal)state<=FAIL;
          else cursor<=cursor+1'b1;
         end else if(area_seal)begin
          if(!empty_seal)state<=IDLE;
          else if(cursor==768)state<=READY;else state<=FAIL;
         end
    READY:if(byte_write || empty_seal || (read_begin && !same_region))state<=FAIL;
          else if(read_begin)begin cursor<=0;state<=READBACK;end
    READBACK:if(read_begin || !same_region)state<=FAIL;
             else if(byte_write)begin
              if(cursor!=byte_offset)state<=FAIL;
              else begin
               actual<=bus_data;high_lane<=cursor[0];pending<=1;
               cursor<=cursor+1'b1;
               if(cursor==1535)state<=DRAIN;
              end
             end
    DRAIN:if(byte_write || read_begin || !same_region)state<=FAIL;
          else if(CHECK_BASE_FIRST && !base_pass)begin base_pass<=1;state<=READY;end
          else state<=PASS;
    PASS:if(byte_write || read_begin || !same_region)state<=FAIL;
    default:state<=FAIL;
   endcase
  end
 end
endmodule
