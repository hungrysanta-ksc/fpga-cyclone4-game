// SPDX-License-Identifier: MIT
// Fault and alias checks independent of the traffic corpus.
`timescale 1ns/1ps
module rows1221_tb;
 bit clk,reset=1,stop,start,seal,sample,request,back_ready;
 always #5 clk=!clk;
 reg [15:0] capture_gen=0,generation=0,planes;
 reg [17:0] sample_addr,query_addr;
 wire hit,reply,back_request;
 wire [15:0] data;
 nes_rows1221 dut(.*);
 task automatic step;@(negedge clk);endtask
 task automatic fresh;
   capture_gen++;generation=capture_gen;start=1;step();start=0;
   repeat(256)step();
 endtask
 task automatic insert(input [13:0] tag,input [2:0] row,input [15:0] payload);
   sample_addr={tag,1'b0,row};planes=payload;sample=1;step();sample=0;
   repeat(35)step();
 endtask
 task automatic read_pair(input [13:0] tag,input [2:0] row,input integer expected);
   seal=1;step();seal=0;request=1;query_addr={tag,1'b0,row};
   repeat(50)begin
     if(hit || back_request)break;
     step();
   end
   if(expected<0)begin
     if(!back_request || hit || reply)$fatal(1,"miss");
     repeat(6)begin step();if(!back_request || hit || reply)$fatal(1,"lost miss");end
     back_ready=1;step();back_ready=0;
   end else begin
     if(!hit || back_request || reply)$fatal(1,"hit");
     step();
     if(!reply || data!==expected[15:0] || back_request)$fatal(1,"pair");
   end
   request=0;step();
   if(reply || hit || back_request)$fatal(1,"stale");
 endtask
 integer i;
 initial begin
   step();reset=0;fresh();
   insert(14'h31,5,16'h8123);insert(14'h2031,5,16'h8f47);insert(14'h31,7,16'h5c77);
   read_pair(14'h31,5,16'h8123);read_pair(14'h2031,5,16'h8f47);
   read_pair(14'h31,7,16'h5c77);read_pair(14'h31,0,-1);
   generation++;read_pair(14'h31,5,-1);
   fresh();
   for(i=0;i<17;i++)insert(i<<8,0,i);
   read_pair(0,0,0);read_pair(15<<8,0,15);read_pair(16<<8,0,-1);
   fresh();
   for(i=0;i<129;i++)insert(i,1,16'hc000+i);
   read_pair(128,1,-1);read_pair(0,1,16'hc000);read_pair(127,1,16'hc07f);
   for(i=0;i<6;i++)begin
     fresh();insert(14'h701,4,16'hc9be);
     seal=1;step();seal=0;
     query_addr={14'h701,1'b0,3'd4};request=1;
     repeat(i)step();
     stop=1;#1;
     if(hit||reply||back_request)$fatal(1,"STOP");
     step();request=0;stop=0;
     fresh();read_pair(14'h701,4,-1);
   end
   $display("PASS1221 alias row generation collision full STOP=6 cold=6");
   $finish;
 end
endmodule
