// SPDX-License-Identifier: MIT
// Scratch-SRAM candidate. The read checker and ARM stream meet only at MATCH.
module nes_row_cart1187(
 input wire clk,reset,stop,
 input wire raw_clk,cell_we,input wire [10:0] cell_addr,input wire [15:0] raw_cell,
 input wire group_we,input wire [4:0] group_addr,input wire [5:0] column,
 input wire snapshot_valid,snapshot_rejected,input wire [15:0] snapshot_gen,input wire [5:0] groups,
 input wire plan_valid,input wire [15:0] plan_gen,input wire [13:0] plan_tag,
 input wire [9:0] plan_slot,output wire plan_take,
 input wire put,last,abort_packet,input wire [7:0] din,input wire [15:0] gen,ordinal,
 input wire close_packet,final_ack,input wire [15:0] ack_gen,
 input wire full_write,full_reference,input wire [11:0] full_addr,input wire [7:0] full_data,
 input wire [10:0] win,output reg [7:0] dout,
 output wire [18:0] ram_addr,output wire oe_n,we_n,inout wire [7:0] ram_data,
 output wire [15:0] request_gen,output wire packet_ready,released,output wire fallback);
 localparam RECEIVE=0,SCAN=1,MATCH=2,DISPLAY=3,COMMIT=4,RECOVER=5;
 reg [2:0] state,mem_phase;
 reg [9:0] scrub;
 reg full_verify,settled,full_pending;
 wire mem_busy=mem_phase!=0;
 reg [15:0] owner;reg [1:0] hist_valid;reg [15:0] hist_gen[0:1];
 reg [7:0] count,matched,idx;reg [1:0] lane;reg [11:0] addr_hold;
 reg packet_bad,sealed; reg [7:0] first;
 assign request_gen=owner;
 assign packet_ready=state==RECEIVE && !sealed;
 reg [12:0] full_count;reg full_error;
 (* ramstyle="M9K" *) reg [19:0] arm[0:127],expected[0:127];
 (* ramstyle="M9K" *) reg [15:0] cells[0:1055];
 reg [5:0] columns[0:31];
 wire [4:0] gid;wire [10:0] ci;
 reg [15:0] cq;
 always @(posedge raw_clk)begin
   if(cell_we && cell_addr<1056)cells[cell_addr]<=raw_cell;
   if(group_we)columns[group_addr]<=column;
 end
 always @(posedge clk)cq<=cells[ci];

 wire reset_path=reset || stop || abort_packet;
 wire start=state==RECEIVE && sealed && snapshot_valid && snapshot_gen==owner &&
            hist_valid==3 && hist_gen[owner[0]]==owner-16'd2 && hist_gen[!owner[0]]==owner-16'd1;
 wire req,change,done,bad;wire [15:0] source_addr;wire [11:0] at;wire [7:0] val;
 wire [6:0] entry=state==DISPLAY?win[7:1]:idx[6:0];
 reg [19:0] record,check;
 reg [10:0] port_q;
 always @(posedge clk)begin
   port_q<=win;record<=arm[entry];check<=expected[entry];
   if(put && state==RECEIVE && lane==2 && count<128)
     arm[count[6:0]]<={addr_hold,din};
   if(state==MATCH && record=={at,val} && settled && idx<count)expected[entry]<={at,val};
   dout<=0;
   if(!reset_path && state==DISPLAY)begin
     if(port_q[10])case(port_q[9:0])
       0:dout<=1;1:dout<=count;2:dout<=owner[7:0];3:dout<=owner[15:8];
       4:dout<=hist_gen[owner[0]][7:0];5:dout<=hist_gen[owner[0]][15:8];default:dout<=0;
     endcase
     else if({1'b0,port_q[7:1]}<count)case(port_q[9:8])
       0:dout<=port_q[0]?{4'd0,record[19:16]}:record[15:8];
       1:dout<=port_q[0]?{4'd0,check[19:16]}:check[15:8];
       2:dout<=record[7:0];3:dout<=check[7:0];
     endcase
   end else if(!reset_path && state==RECOVER && port_q==1030)
     dout<={7'd0,full_verify && full_count==4096 && !full_error && !full_pending && !mem_busy};
   else if(!reset_path && state==RECOVER && port_q==1024)dout<=2;
 end

 // The scanner enumerates each map byte once. Equal cardinality plus one
 // match for every scanner byte rejects duplicate or missing ARM addresses.
 wire take=state==MATCH && settled && idx<count && record=={at,val};
 wire [7:0] read_byte=ram_data;
 wire scan_grant;
 nes_row_scan1187 scanner(.clk(clk),.reset(reset_path),.stop(state==RECOVER),
   .start(start),.cold(1'b0),.bank(owner[0]),.groups(groups),
   .group_id(gid),.first_column(columns[gid]),.cell_index(ci),.cell_word(cq),
   .request(req),.grant(scan_grant),.address(source_addr),.data(read_byte),
   .valid(change),.take(take),.offset(at),.value(val),.done(done),.bad(bad),.busy());

 // The external SRAM has separate pins from CHR PSRAM. Bindings arrive only
 // after actual tile completion; they take priority between SRAM transactions.
reg [1:0] mem_client,bind_part;
 reg [15:0] ma;reg [7:0] md;reg writing;
reg [11:0] fa;reg [7:0] fv;
 wire commit_req=state==COMMIT && settled && idx<count;
 wire mem_done=mem_phase==5 && !reset_path;
 assign plan_take=mem_done && mem_client==1 && bind_part==2;
 assign scan_grant=mem_done && mem_client==0;
 assign ram_addr={3'b111,ma};
 assign oe_n=reset_path || !mem_busy || writing;
 assign we_n=reset_path || !writing || !(mem_phase>=2 && mem_phase<=3);
 assign ram_data=!reset_path && mem_busy && writing ? md : 8'hzz;
 always @(posedge clk)begin
   if(reset_path)begin scrub<=0;mem_phase<=0;bind_part<=0;end
   else if(!mem_busy)begin
     if(!scrub[9])begin
       mem_client<=3;writing<=1;ma<={6'b100000,scrub[8:0],1'b1};md<=0;mem_phase<=1;
     end else if(full_pending)begin
       mem_client<=2;writing<=!full_verify;ma<={3'b101,owner[0],fa};md<=fv;mem_phase<=1;
     end else if(plan_valid)begin
       mem_client<=1;writing<=1;mem_phase<=1;
       case(bind_part)
         0:begin ma<={1'b0,plan_gen[0],plan_tag};md<=plan_slot[7:0];end
         1:begin ma<={6'b100000,plan_gen[0],plan_slot[7:0],1'b0};md<=plan_tag[7:0];end
         2:begin ma<={6'b100000,plan_gen[0],plan_slot[7:0],1'b1};md<={2'b10,plan_tag[13:8]};end
       endcase
     end else if(commit_req)begin
       mem_client<=3;writing<=1;ma<={3'b101,owner[0],record[19:8]};md<=record[7:0];mem_phase<=1;
     end else if(req)begin
       mem_client<=0;writing<=0;ma<=source_addr;mem_phase<=1;
     end
   end else if(mem_done)begin
     mem_phase<=0;if(!scrub[9])scrub<=scrub+1'b1;
     if(mem_client==1)bind_part<=bind_part==2?0:bind_part+1'b1;
   end else mem_phase<=mem_phase+1'b1;
 end
 assign released=snapshot_valid && snapshot_gen==owner && done && !bad && matched==count && state==SCAN;
 assign fallback=state==RECOVER;
 always @(posedge clk)begin
   if(reset_path)begin
     state<=RECEIVE;hist_valid<=0;sealed<=0;lane<=0;count<=0;packet_bad<=0;first<=0;
     full_verify<=0;full_count<=0;full_pending<=0;full_error<=0;settled<=0;
   end else begin
     if(mem_done && mem_client==2)begin
       full_pending<=0;
       if(full_verify && ram_data!=fv)full_error<=1;
       if(!full_verify && full_count==4096)begin full_verify<=1;full_count<=0;end
     end
     if(state==RECEIVE)begin
       if(put)begin
         if(sealed || count>=128 || (count!=0 && owner!=gen))packet_bad<=1;
         owner<=gen;
         case(lane)
           0:addr_hold[7:0]<=din;
           1:begin addr_hold[11:8]<=din[3:0];if(|din[7:4])packet_bad<=1;end
           2:count<=count+1'b1;
         endcase
         lane<=lane==2?0:lane+1'b1;
       end
       if(last)begin
         owner<=gen;first<=count;
         if(lane!=0 || ordinal!=first || sealed || packet_bad || (count!=0 && owner!=gen))begin
           state<=RECOVER;full_error<=1;
         end else if(close_packet)sealed<=1;
       end
       if(sealed)begin
         if(start)begin state<=SCAN;matched<=0;end
         else if(snapshot_rejected || hist_valid!=3 || (snapshot_valid && snapshot_gen!=owner) ||
                 hist_gen[owner[0]]!=owner-16'd2 || hist_gen[!owner[0]]!=owner-16'd1)state<=RECOVER;
       end
     end else if(state==SCAN)begin
       if(snapshot_rejected || !snapshot_valid || snapshot_gen!=owner || bad)state<=RECOVER;
       else if(done)state<=matched==count?DISPLAY:RECOVER;
       else if(change)begin idx<=0;settled<=0;state<=MATCH;end
     end else if(state==MATCH)begin
       if(snapshot_rejected || !snapshot_valid || snapshot_gen!=owner || idx>=count)state<=RECOVER;
       else if(!settled)settled<=1;
       else if(take)begin matched<=matched+1'b1;state<=SCAN;end
       else begin idx<=idx+1'b1;settled<=0;end
     end else if(state==DISPLAY && final_ack && ack_gen==owner)begin
       hist_valid[owner[0]]<=0;idx<=0;settled<=0;state<=COMMIT;
     end else if(state==COMMIT)begin
       if(idx==count)begin hist_valid[owner[0]]<=1;hist_gen[owner[0]]<=owner;
         state<=RECEIVE;count<=0;first<=0;sealed<=0;settled<=0;end
       else if(mem_done && mem_client==3 && scrub[9])begin idx<=idx+1'b1;settled<=0;end
       else settled<=1;
     end else if(state==RECOVER)begin
       if(full_write)begin
         if(full_count!={1'b0,full_addr} || full_pending || full_reference==full_verify)full_error<=1;
         else begin full_pending<=1;fa<=full_addr;fv<=full_data;full_count<=full_count+1'b1;end
       end
       if(final_ack && ack_gen==owner && full_verify && full_count==4096 && !full_pending && !full_error)begin
         hist_valid[owner[0]]<=1;hist_gen[owner[0]]<=owner;state<=RECEIVE;
         count<=0;first<=0;sealed<=0;lane<=0;packet_bad<=0;full_count<=0;full_verify<=0;
       end
     end
   end
 end
endmodule
