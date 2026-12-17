// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module spool_directory1193_tb;
 reg raw_clk=0,clk=0,reset=1;
 always #23.467 raw_clk=!raw_clk;
 always #6 clk=!clk;
 reg begin_frame=0,capture_done=0,cell_we=0,group_we=0,inspect_column=0;
 reg [15:0] next_gen,cell_word,inspect_gen;
 reg [5:0] capture_groups=32,column,groups=32;
 reg [4:0] group_addr,inspect_group;
 reg [10:0] cell_addr;
 wire write_req,column_ready,complete,failed,collision;
 wire [15:0] write_addr;
 wire [7:0] write_data;
 wire [5:0] first_col;
 integer tick=0,writes=0,colliding_updates=0;
 wire write_done=write_req && tick%5==0;
 nes_row_spool1189 dut(.*);

 function automatic [5:0] expected_column(input integer gen,grp);
   return 6'(17*gen+11*grp);
 endfunction
 function automatic [15:0] expected_word(input integer gen,idx);
   return 16'(gen*1343+idx*67);
 endfunction

 always @(posedge clk)begin : check_write
   integer offset,grp;
   reg [15:0] w;
   tick<=tick+1;
   if(write_done)begin
     offset=writes%(32*66);grp=offset/66;
     w=expected_word(next_gen,offset/2);
     if(write_addr!==16'(16'hc000 + ((next_gen%2)*4096) + offset) ||
        write_data!==(offset%2 ? w[15:8]:w[7:0])) $fatal(1,"row data %d",writes);
     if(offset%66==65 && inspect_column && inspect_gen[0]==next_gen[0] && inspect_group==grp)begin
       if(column_ready!==0)$fatal(1,"column was ready during replacement");
       colliding_updates++;
     end
     writes++;
   end
 end
 task check_column(input integer gen,grp);
   @(negedge clk);inspect_gen=gen;inspect_group=grp;inspect_column=1;
   #1;
   while(column_ready!==1)begin @(negedge clk);#1;end
   if(first_col!==expected_column(gen,grp))$fatal(1,"stale column g%0d r%0d = %h",gen,grp,first_col);
 endtask
 task send_row(input integer gen,grp);
   @(negedge raw_clk);group_addr=grp;column=expected_column(gen,grp);group_we=1;
   @(negedge raw_clk);group_we=0;
   for(int i=0;i<33;i++)begin
     cell_we=1;cell_addr=grp*33+i;cell_word=expected_word(gen,cell_addr);
     @(negedge raw_clk);
   end
   cell_we=0;
 endtask
 initial begin
   repeat(5)@(negedge raw_clk);reset=0;
   for(int gen=1;gen<=3;gen++)begin
     @(negedge raw_clk);next_gen=gen;begin_frame=1;
     @(negedge raw_clk);begin_frame=0;
     for(int grp=0;grp<32;grp++)begin
       if(gen==1)begin inspect_column=0;inspect_gen='x;inspect_group='x;end
       else if(gen==2)check_column(1,31-grp);
       else check_column(1,grp);
       send_row(gen,grp);
       wait(writes==((gen-1)*32+grp+1)*66);
       if(gen==2)check_column(1,31-grp);
       if(gen==3)check_column(3,grp);
       repeat(5)@(negedge raw_clk);
     end
     capture_done=1;@(negedge raw_clk);capture_done=0;
     check_column(gen,31);
     if(!complete || failed || collision)$fatal(1,"gen %d not complete",gen);
     for(int i=0;i<32;i++)check_column(gen,(i*17)%32);
   end
   if(writes!=6336 || colliding_updates!=32)$fatal(1,"coverage %d %d",writes,colliding_updates);
   $display("PASS1193 column directory 96 rows, 6336 scratch writes, 32 simultaneous replacements");
   $finish;
 end
 initial begin #10000000;$fatal(1,"timeout");end
endmodule
