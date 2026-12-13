// SPDX-License-Identifier: MIT
`timescale 1ps/1ps
module defer1222_tb;
 bit clk,reset=1,cancel,miss,accept,respond,emitting;
 wire reserve,advance,request,pending,patch;
 wire [21:0] address;
 wire [10:0] dest;
 wire [7:0] value;
 reg [17:0] query;
 reg [10:0] cursor;
 reg [15:0] pair;
 nes_defer1222 dut(.*);
 always #5 clk=~clk;
 task automatic step;
   @(negedge clk);
 endtask
 task automatic run_pair(input integer cut);
   integer i;
   query=18'h190c0;cursor=16;miss=1;#1;
   if(!reserve || pending)$fatal(1,"stale");
   step();query=18'h190c1;cursor=18;
   for(i=1;i<8;i++)begin
     if(!pending || reserve || address!==22'h2190c0 || request!==(i==4) || advance!==(i==1))
       $fatal(1,"wrong phase %d",i);
     if(i==cut)begin
       cancel=1;respond=1;#1;
       if(patch || reserve)$fatal(1,"write on cancel");
       step();cancel=0;miss=0;respond=0;#1;
       if(patch || pending || request)$fatal(1,"not idle");
       return;
     end
     if(i>=6)begin
       emitting=1;#1;
       if(patch)$fatal(1,"collision");
       step();emitting=0;#1;
       if(!patch || dest!==10+i || value!==(i==6 ? 8'h65 : 8'h43))$fatal(1,"wrong patch");
     end
     accept=i==4;respond=i==5;pair=respond ? 16'h4365 : 16'hxxxx;
     emitting=i==2 || i==3;
     step();accept=0;respond=0;emitting=0;
   end
   miss=0;#1;if(pending || patch)$fatal(1,"busy");
 endtask
 initial begin
   step();reset=0;
   for(integer i=1;i<8;i++)begin run_pair(i);run_pair(0);end
   $display("PASS1222 abort=7 restart=7");$finish;
 end
endmodule
