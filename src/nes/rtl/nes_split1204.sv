// SPDX-License-Identifier: MIT
// One synchronous 128-entry journal. Scan a stable, compiled map forward,
// then read each interval afresh in reverse. The inactive history may be
// edited on checked beats but is not a usable base until display ACK.
// Contract: a single clock, non-repeating tickets, a one-cycle paired read,
// and an upstream lease covering map AND side data through 'released'.
// Downstream must verify actual tile/side/map consumption before side_done.
// ROW_MODE closes each pair of 64-byte map rows independently. The caller
// remaps address bits, withholds grant before row commitment, bounds the
// combined journal at the consumer, and withholds final receipt until seal.
module nes_split1204 #(parameter bit ROW_MODE=0,parameter bit MAP_ONLY=0) (
 input wire clk, reset, stop, start, owned,
 input wire [31:0] ticket, side_ticket, ack_ticket,
 input wire side_done, side_bank, ack, ack_bank,
 input wire [2:0] side_kind, // 0..3 tile, palette, OAM, scroll/raw; 4 map
 input wire grant, take,
 input wire [7:0] page_q, history_q,
 output wire reverse_sample, request, write, valid, map_drained, publish, released,
 output wire [11:0] address,
 output wire [19:0] record, expected,
 output wire target, chunk_end,
 output reg active, cold, fault, retired,
 output reg [31:0] owner,
 output reg [1:0] usable
);
 localparam IDLE=0, FETCH=1, SAMPLE=2, OFFER=3, DRAIN=4, DISPLAY=5;
 reg [2:0] state;
 reg [4:0] received;
 reg [11:0] pos, first, last;
 reg backwards, second, tail;
 reg [7:0] count;
 reg [19:0] check_q, journal_q;
 (* ramstyle="M9K" *) reg [19:0] journal [0:127];
 wire different=cold || page_q!=history_q;
 wire scanning=state==FETCH || state==SAMPLE || state==OFFER || state==DRAIN;
 wire live=!stop && !reset && !fault;
 wire stable=live && owned && ticket==owner;
 assign target=!active;
 assign reverse_sample=stable && backwards && state==SAMPLE;
 assign request=stable && state==FETCH;
 assign record=journal_q;
 assign expected=check_q;
 assign valid=stable && state==OFFER;
 assign write=valid && take && grant;
 assign address=pos;
 assign chunk_end=valid && count==1;
 assign map_drained=stable && state==DRAIN;
 assign released=live && state==DISPLAY;
 assign publish=live && state==DISPLAY;
 wire [6:0] read_index=count[6:0]-7'd1;
 always @(posedge clk) begin
   if(stable && state==SAMPLE && !backwards && different && !(tail && !cold))
     journal[count[6:0]]<={pos,page_q};
   journal_q<=journal[read_index];
 end

 // Advance past a reverse read. The current beat, if present, has been
 // checked and accepted. Never write history while a beat is stalled.
 task automatic advance;
   input [7:0] left;
   begin
     count<=left;
     if(pos!=first)begin pos<=pos-1'b1;state<=FETCH;end
     else if(left!=0)fault<=1;
     else if(&last)state<=DRAIN;
     else begin
       pos<=last+1'b1;first<=last+1'b1;backwards<=0;tail<=second;second<=!ROW_MODE;state<=FETCH;
     end
   end
 endtask

 always @(posedge clk) begin
   retired<=0;
   if(scanning && stable && side_done && side_ticket==owner && side_bank==target)begin
     if(!side_kind[2])received[side_kind[1:0]]<=1'b1;
     else if(side_kind==4 && state==DRAIN)received[4]<=1'b1;
   end
   if(reset || stop || fault) begin
     state<=IDLE;usable<=0;fault<=0;
     if(reset)begin active<=0;owner<=0;cold<=1;end
   end else if(scanning && !stable)begin
     fault<=1;usable<=0;
   end else case(state)
     IDLE:if(start && owned)begin
       received<=0;cold<=!usable[target];usable[target]<=0;owner<=ticket;
       pos<=0;first<=0;count<=0;backwards<=0;second<=0;tail<=0;state<=FETCH;
     end
     FETCH:if(grant)state<=SAMPLE;
     SAMPLE:if(!backwards)begin
       if(different)count<=count+1'b1;
       if(&pos || (ROW_MODE && &pos[6:0]) || (different && count==127))begin
         last<=pos;backwards<=1;state<=FETCH;
       end else begin pos<=pos+1'b1;state<=FETCH;end
       // Overflow after two chunks may have touched the inactive bank.
       // Discard it and retry via full restore, never a partial display.
       if(!cold && tail && different)fault<=1;
     end else if(different)begin
       if(count==0 || journal_q!={pos,page_q})fault<=1;
       else begin check_q<={pos,page_q};state<=OFFER;end
     end else advance(count);
     OFFER:if(write)advance(count-1'b1);
     DRAIN:if(MAP_ONLY?received[4]:&received)state<=DISPLAY;
     DISPLAY:if(ack && ack_ticket==owner && ack_bank==target)begin
       usable[target]<=1;active<=target;state<=IDLE;retired<=1;
     end
     default:fault<=1;
   endcase
 end
endmodule
