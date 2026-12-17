// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module spool1189_tb;
 reg raw_clk=0,clk=0;always #23.467 raw_clk=!raw_clk;always #6 clk=!clk;
 reg reset=1,begin_frame=0,capture_done=0,group_we=0,cell_we=0;
 reg [15:0] next_gen,cell_word,inspect_gen;
 reg [5:0] capture_groups=1,column,groups=1;
 reg [4:0] group_addr=0,inspect_group=0;
 reg [10:0] cell_addr;
 reg serve=0;integer delay=0;
 wire write_req,complete,failed,collision,column_ready;
 wire inspect_column=1;
 wire [7:0] write_data;wire [15:0] write_addr;wire [5:0] first_col;
 wire write_done=write_req && serve && delay==5;
 nes_row_spool1189 dut(.*);
 reg [7:0] ram[0:8191];integer writes=0;
 always @(posedge clk)begin
   if(reset || !serve || !write_req || write_done)delay<=0;else delay<=delay+1;
   if(write_done)begin ram[write_addr[12:0]]<=write_data;writes<=writes+1;end
 end
 task step;@(negedge raw_clk);endtask
 task clear;
   reset=1;repeat(4)step();reset=0;repeat(3)step();
 endtask
 task row(input integer gen);
   next_gen=gen;begin_frame=1;step();begin_frame=0;
   column=gen;group_we=1;step();group_we=0;
   for(int i=0;i<33;i++)begin cell_word=gen*256+i;cell_addr=i;cell_we=1;step();end
   cell_we=0;capture_done=1;step();capture_done=0;
 endtask
 task check_row(input integer gen);
   for(int i=0;i<33;i++)begin
     if({ram[(gen%2)*4096+2*i+1],ram[(gen%2)*4096+2*i]}!==16'(gen*256+i))$fatal(1,"bad SRAM row");
   end
 endtask
 initial begin
   clear();inspect_gen=1;serve=1;row(1);wait(complete);check_row(1);repeat(4)step();
   // Opposite bank can start capture while the original is still being inspected.
   row(2);wait(writes==132);repeat(4)step();
   if(!complete || failed || collision || first_col!=1)$fatal(1,"next capture destroyed original");
   check_row(1);check_row(2);
   serve=0;row(3);wait(write_req);#1;
   if(!collision || complete)$fatal(1,"same-bank overwrite not excluded");
   // STOP while a write is stalled prevents the pending byte from committing.
   clear();if(write_req || complete || failed || writes!=132)$fatal(1,"stale write after STOP");
   row(5);wait(write_req);row(6);repeat(6)step();
   if(!failed || complete)$fatal(1,"blocked row capture not rejected");
   clear();inspect_gen=7;serve=1;row(7);wait(complete);check_row(7);
   $display("PASS1189 next capture, same-bank collision, overrun, cancelled write and cold restart");
   $finish;
 end
 initial begin #200000;$fatal(1,"row test timeout");end
endmodule
