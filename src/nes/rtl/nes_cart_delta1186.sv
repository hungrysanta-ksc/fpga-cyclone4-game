// SPDX-License-Identifier: MIT
// Canonical map ingress (32 ordered, CRC-checked E1 chunks). Unchecked writes
// can only reach the unpublished capture page. One owner holds the journal until ACK.
module nes_cart_delta1186(
 input wire clk,reset,stop,
 input wire put,finish,abort_frame,
 input wire [15:0] generation,ordinal,
 input wire [6:0] byte_index,input wire [7:0] din,
 input wire verify_write,input wire [11:0] verify_address,input wire [7:0] verify_byte,
 input wire final_ack,input wire [15:0] ack_generation,
 input wire [10:0] read_addr,output wire [7:0] dout,
 output wire released,output wire accepting
);
 localparam LOAD=0,START=1,SCAN=2,COPY=3,DRAIN=4,WAIT_ACK=5,COMMIT=6;
 reg [2:0] state;
 reg [4:0] chunk;
 reg [15:0] owner,load_owner;reg page_complete;
 wire live=!reset && !stop && !abort_frame;
 wire load_slot=(state==LOAD || state==WAIT_ACK || state==COMMIT) && !page_complete;
 wire ordered=ordinal=={11'd0,chunk} && (chunk==0 || load_owner==generation);
 assign accepting=load_slot && ordered && !stop && !reset;
 wire bad=finish && (!accepting || !ordered);
 wire full;reg [7:0] previous;
 reg [12:0] verified;
 reg pending_verify,verify_failed;
 reg [7:0] observed;
 wire checking=state==WAIT_ACK && full;
 wire verify_mismatch=pending_verify && previous!=observed;
 wire full_checked=verified==4096 && !pending_verify && !verify_failed;
 wire cancel=!live || bad || (state==WAIT_ACK && full && final_ack &&
                              ack_generation==owner && !full_checked);
 reg [11:0] cursor;
 wire [11:0] scan_address;
 wire [12:0] history_address;
 wire history_write,committing,scan_done,ready;
 wire [7:0] history_value,count;
 wire [11:0] read_offset=state==COPY ? cursor : scan_address;
 (* ramstyle="M9K" *) reg [7:0] collected[0:4095];
 (* ramstyle="M9K" *) reg [7:0] histories[0:8191];
 reg [7:0] captured;
 reg copy_pending;reg [11:0] copied_offset;
 always @(posedge clk)begin
   if(put && accepting && ordered)
     collected[{chunk,byte_index}]<=din;
   captured<=collected[read_offset];
   previous<=histories[checking?{owner[0],verify_address}:history_address];
   if(live && (copy_pending || history_write))
     histories[copy_pending?{owner[0],copied_offset}:history_address]<=copy_pending?captured:history_value;
 end
 always @(posedge clk)begin
   if(cancel || !checking)begin verified<=0;pending_verify<=0;verify_failed<=0;end
   else begin
     pending_verify<=verify_write;
     if(verify_mismatch)verify_failed<=1;
     if(verify_write)begin
       observed<=verify_byte;
       if(verified=={1'b0,verify_address})verified<=verified+1'b1;
       else verify_failed<=1;
     end
   end
 end
 wire matched=state==WAIT_ACK && final_ack && ack_generation==owner;
 wire [7:0] journal_data;
 nes_capture_delta1185 scanner(.clk(clk),.reset(reset),.stop(cancel),
   .start(state==START),.base_valid(1'b1),.grant(1'b1),
   .generation(owner),.ack_generation(ack_generation),.final_ack(matched),
   .full_restore_commit(matched && full),.history_address(history_address),
   .history_write(history_write),.history_committing(committing),
   .history_write_data(history_value),.request(),.address(scan_address),
   .current_data(captured),.history_data(previous),.released(scan_done),
   .ready(ready),.full_required(full),.count(count),.window_address(read_addr),
   .window_data(journal_data),.change(),.expected());
 reg status_stage,status_page;
 always @(posedge clk)begin status_stage<=read_addr==11'h406;status_page<=status_stage;end
 assign dout=live && state==WAIT_ACK ? (status_page?{7'd0,full && full_checked}:journal_data) : 0;
 assign released=live && ((state==SCAN && scan_done && !full) || state==DRAIN);
 always @(posedge clk)begin
   copy_pending<=0;
   if(cancel)begin state<=LOAD;chunk<=0;page_complete<=0;end
   else begin
     if(finish)begin
       load_owner<=generation;chunk<=chunk+1'b1;
       if(&chunk)page_complete<=1;
     end
     case(state)
     LOAD:if(page_complete)begin owner<=load_owner;page_complete<=0;state<=START;end
     START:state<=SCAN;
     SCAN:if(scan_done)begin cursor<=0;state<=full?COPY:WAIT_ACK;end
     COPY:begin
       copied_offset<=cursor;copy_pending<=1;cursor<=cursor+1'b1;
       if(&cursor)state<=DRAIN;
     end
     DRAIN:state<=WAIT_ACK;
     WAIT_ACK:if(matched)state<=COMMIT;
     COMMIT:if(!committing && !ready)state<=LOAD;
     default:state<=LOAD;
   endcase
   end
 end
endmodule
