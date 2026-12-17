// SPDX-License-Identifier: MIT
// Clocked capture snapshots. Bits 41/40 distinguish END, capture and tile binding.
// A snapshot and its END may arrive in either order. Only the complete pair owns
// a checker input, until that generation's final display ACK.
module nes_snapshot1192(
 input wire clk,raw_clk,reset,capture,eligible,input wire [15:0] capture_gen,
 input wire [5:0] capture_groups,input wire binding,ending,unsupported,
 input wire [15:0] binding_gen,input wire [9:0] slot,input wire [13:0] tag,
 output wire bind_valid,input wire bind_take,output wire [39:0] bind_word,
 input wire owner_known,input wire [15:0] owner,input wire final_ack,input wire [15:0] ack_gen,
 output wire valid,rejected,fatal,output wire [15:0] generation,output wire [5:0] groups);
 wire source_ready,notice_valid;
 wire [41:0] word;
 reg pending,raw_bad;
 reg [22:0] notice;
 wire binding_event=binding||ending;
 // Bindings retain priority. A capture can wait in this slot for the existing
 // mailbox; a second unaccepted capture requests the full-update path.
 wire send_notice=pending&&!binding_event;
 always @(posedge raw_clk or posedge reset) begin
   if(reset)begin pending<=0;raw_bad<=0;end
   else begin
     if(send_notice&&source_ready)pending<=0;
     if(capture)begin
       if(pending&&!(send_notice&&source_ready))raw_bad<=1;
       else begin notice<={capture_gen,eligible,capture_groups};pending<=1;end
     end
     if(unsupported || (binding_event&&!source_ready) || (binding&&ending))raw_bad<=1;
   end
 end
 nes_native_mailbox165 #(.WIDTH(42)) row_binding(.src_clk(raw_clk),.dst_clk(clk),.reset(reset),
   .src_valid(binding_event||pending),.src_ready(source_ready),
   .src_data(send_notice?{2'b01,notice[22:7],17'b0,notice[6:0]}:{ending,1'b0,binding_gen,slot,tag}),
   .dst_valid(notice_valid),.dst_ready(word[41]||word[40]||bind_take),.dst_data(word));
 assign bind_word=word[39:0];
 assign bind_valid=notice_valid&&!word[41]&&!word[40];
 (* async_reg="true" *) reg [1:0] bad_sync;
 reg host_bad,last_end_bank;
 reg [1:0] captured,ended,ok,retired;
 reg [15:0] bank_gen[0:1];
 reg [5:0] bank_groups[0:1];
 wire incoming=notice_valid&&(word[41]||word[40]);
 wire bank=word[24],ack_bank=ack_gen[0];
 wire [15:0] incoming_gen=word[39:24];
 wire [1:0] occupied=captured|ended;
 wire release_exact=final_ack&&occupied[ack_bank]&&bank_gen[ack_bank]==ack_gen;
 wire same_slot_retire=release_exact&&ack_bank==bank;
 wire conflict=(occupied[bank]&&bank_gen[bank]!=incoming_gen&&!same_slot_retire) ||
               (retired[bank]&&bank_gen[bank]==incoming_gen) ||
               (same_slot_retire&&ack_gen==incoming_gen) ||
               (occupied[bank]&&!same_slot_retire&&
                ((word[41]&&ended[bank])||(word[40]&&captured[bank])));
 always @(posedge clk or posedge reset)begin
   if(reset)begin
     bad_sync<=0;captured<=0;ended<=0;retired<=0;host_bad<=0;last_end_bank<=0;
   end else begin
     bad_sync<={bad_sync[0],raw_bad};
     if(release_exact)begin captured[ack_bank]<=0;ended[ack_bank]<=0;retired[ack_bank]<=1;end
     if(incoming)begin
       if(conflict)host_bad<=1;
       else begin
         bank_gen[bank]<=incoming_gen;retired[bank]<=0;
         if(word[41])begin ended[bank]<=1;last_end_bank<=bank;end
         else begin captured[bank]<=1;ok[bank]<=word[6];bank_groups[bank]<=word[5:0];end
       end
     end
   end
 end
 wire head=(ended==2'b11)?!last_end_bank:ended[1];
 wire select_bank=owner_known?owner[0]:head;
 wire owner_match=!owner_known||bank_gen[select_bank]==owner;
 wire complete=captured[select_bank]&&ended[select_bank];
 assign generation=owner_known?owner:bank_gen[head];
 assign groups=bank_groups[select_bank];
 assign fatal=host_bad||bad_sync[1]||(incoming&&conflict);
 // Both notice streams are ordered across generations. Once the successor
 // has delivered the same event, a missing event cannot still be in the mailbox.
 wire next_bank= !select_bank;
 wire next_tag=(bank_gen[next_bank]==generation+16'd1);
 wire missed=(owner_known||ended[head])&&next_tag&&
       ((!captured[select_bank]&&captured[next_bank]) || (owner_known&&!ended[select_bank]&&ended[next_bank]));
 assign rejected=fatal||missed||(complete&&(!owner_match||!ok[select_bank]||groups==0||groups>32));
 assign valid=!reset&&complete&&owner_match&&!rejected;
endmodule
