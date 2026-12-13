// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module stream1206_guard_tb;
 bit clk,reset,stop,start,seal,valid_geometry,line,patched,changed,copying,sprite;
 bit [7:0] y,count;
 bit [5:0] group_no,col,x;
 bit [14:0] cell_in;
 bit [6:0] spr_index;
 bit [48:0] spr_data;
 wire map_put,obj_put,issue,done,fault;
 wire [10:0] word_at;
 wire [15:0] value;
 wire [31:0] oam;
 wire [6:0] oam_index;
 wire [7:0] slot,mask;
 wire [12:0] tag;
 wire shared_req,sampled;
 wire [6:0] shared_index;
 nes_stream1206
 `ifdef SLOTS1210
   #(.PACKED_SLOTS(1))
 `endif
 dut(.shared_grant(1'b0),.shared_data(49'd0),.*);
 always #5 clk=~clk;
 task automatic step;@(negedge clk);endtask
 task automatic restart;
   begin
     stop=1;#1;if(map_put||obj_put||issue)$fatal(1,"STOP beat");
     @(posedge clk);step();stop=0;seal=0;valid_geometry=1;group_no=0;count=0;
     if(done||fault)$fatal(1,"uncleared ticket");
     start=1;step();start=0;
   end
 endtask
 task automatic row(input integer length);
   begin
     line=1;changed=1;step();line=0;group_no=1;
     for(integer i=0;i<length;i++)begin
       x=i;copying=1;cell_in=123;step();
     end
     copying=0;
   end
 endtask
 initial begin
   reset=1;step();reset=0;
   restart();row(1);wait(map_put);#1;
   if(!issue||slot!=1)$fatal(1,"cold");
   restart();row(32);seal=1;step();if(!fault)$fatal(1,"partial");
   restart();valid_geometry=0;seal=1;step();if(!fault)$fatal(1,"invalid geometry");
   restart();sprite=1;count=1;spr_data={3'd0,8'hff,38'd11};step();sprite=0;
   seal=1;wait(obj_put);#1;
   if(!issue||slot!=0)$fatal(1,"object");
   restart();row(33);seal=1;
   while(!done)begin
     if(fault || (map_put && (slot!=1 || tag!=123)))$fatal(1,"restart");
     step();
   end
   restart();if(dut.bg_size!=1 || dut.obj_size!=0)$fatal(1,"stale slots");
   $display("PASS1206 stop");$finish;
 end
 initial begin repeat(3000)step();$fatal(1,"timeout");end
endmodule
