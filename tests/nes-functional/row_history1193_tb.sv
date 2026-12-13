// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module row_history1193_tb;
 reg clk=0;always #5 clk=!clk;
 reg reset=1,stop=0,start=0,commit_mask=0,bank=0;
 reg [5:0] groups=0;reg [15:0] noise=16'hc51a;
 integer frame=0,cycles=0,changes=0;
 wire [4:0] group_id[2];wire [10:0] cell_index[2];wire cell_want[2],last_cell[2],closed[2];
 wire request[2],valid[2],done[2],bad[2];wire [15:0] addr[2];wire [11:0] off[2];wire [7:0] value[2];
 wire [5:0] first_column=6'(group_id[0]*7+frame*11);
 wire [7:0] slot=8'd1+{3'b0,group_id[0]};
 wire [15:0] cell_word={group_id[0][3:2],6'h15,slot};
 wire column_ready=noise[1:0]!=0;
 wire grant=request[0] && noise[3:1]!=0;
 wire cell_ready=cell_want[0] && noise[8:7]!=0;
 wire take=valid[0] && noise[6:5]!=0;
 reg [7:0] data;reg [15:0] history_word;
 always @*begin
   // All tiles have valid, reversible dictionary entries. Control which spans
   // differ between the two map banks without using either DUT's mask state.
   history_word={4'b0010,group_id[0][3:2],2'b00,slot};
   if((addr[0][12]+addr[0][11]+group_id[0]+frame)%3==0)history_word=history_word^16'h0401;
   if(!addr[0][15])data=addr[0][7:0];
   else if(addr[0][15:10]==6'b100000)data=addr[0][0]?8'h95:addr[0][8:1];
   else data=addr[0][0]?history_word[15:8]:history_word[7:0];
 end
`define PORTS(N) .clk(clk),.reset(reset),.stop(stop),.start(start),.bank(bank),.full_seed(stop), \
 .commit_mask(commit_mask),.column_ready(column_ready),.groups(groups),.first_column(first_column), \
 .group_id(group_id[N]),.cell_index(cell_index[N]),.cell_want(cell_want[N]),.cell_ready(cell_ready), \
 .cell_error(1'b0),.cell_word(cell_word),.last_cell(last_cell[N]),.cells_closed(closed[N]), \
 .request(request[N]),.grant(grant),.address(addr[N]),.data(data),.valid(valid[N]), \
 .offset(off[N]),.value(value[N]),.take(take),.done(done[N]),.bad(bad[N])
 reference_scan1192 old_scan(`PORTS(0));
 nes_row_scan1188 new_scan(`PORTS(1));
`undef PORTS
 always @(posedge clk)begin
   noise<={noise[14:0],noise[15]^noise[13]^noise[12]^noise[10]};
   if(!reset)begin
     cycles<=cycles+1;
     if({request[0],valid[0],done[0],bad[0],closed[0],cell_want[0]}!==
        {request[1],valid[1],done[1],bad[1],closed[1],cell_want[1]})$fatal(1,"handshake %0d",cycles);
     if(request[0] && addr[0]!==addr[1])$fatal(1,"SRAM address");
     if(cell_want[0] && {group_id[0],cell_index[0],last_cell[0]}!=={group_id[1],cell_index[1],last_cell[1]})$fatal(1,"cell");
     if(valid[0] && {off[0],value[0]}!=={off[1],value[1]})$fatal(1,"change");
     if(take)changes<=changes+1;
   end
 end
 task stop_and_seed;
   stop=1;@(negedge clk);stop=0;@(negedge clk);
   if({new_scan.page1_history,new_scan.page0_history}!==~64'd0 || new_scan.uncommitted)$fatal(1,"invalidation");
 endtask
 task scan(input integer id,input integer group_count,input integer abort_span,input bit retire);
   frame=id;groups=group_count;bank=id%2;start=1;@(negedge clk);start=0;
   if(abort_span>=0)begin
     wait(group_id[0]==abort_span && cell_want[0]);@(negedge clk);stop_and_seed();
   end else begin
     wait(done[0]);@(negedge clk);
     if(bad[0] || !closed[0] || !new_scan.uncommitted ||
        old_scan.pending_mask!=={new_scan.page1_history,new_scan.page0_history})$fatal(1,"full mask");
     if(retire)begin
       repeat(13)@(negedge clk);commit_mask=1;@(negedge clk);commit_mask=0;@(negedge clk);
       if(new_scan.uncommitted || old_scan.previous_mask!=={new_scan.page1_history,new_scan.page0_history})$fatal(1,"retire");
     end else stop_and_seed();
   end
 endtask
 initial begin
   repeat(3)@(negedge clk);reset=0;@(negedge clk);
   scan(1,32,-1,1);scan(2,23,-1,1);scan(3,32,17,0);scan(4,12,-1,1);
   scan(5,32,-1,0);scan(6,1,-1,1);scan(7,31,-1,1);scan(8,32,0,0);scan(9,32,-1,1);
   if(changes<1000)$fatal(1,"insufficient changes");
   $display("PASS1193 row scanner exact bus/changes, 7 complete frames, 2 partial STOPs, withheld ACK, %0d cycles, %0d changes",cycles,changes);
   $finish;
 end
 initial begin #10000000;$fatal(1,"timeout");end
endmodule
