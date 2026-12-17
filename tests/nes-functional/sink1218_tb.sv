// SPDX-License-Identifier: MIT
// Second sweep after moving channel 4 setup. Keep the absolute SPI slots
// and both CPU bus schedules. No direct manipulation of the queue contents.
`timescale 1ns/1ps
module sink1218_tb;
 bit clk,dst_clk,reset=1,ss14=1,sck14,mosi14;
 integer ticks=0,g14,fd,stamp,n;
 always #5 clk=~clk;
 always @(posedge clk)ticks++;
 always #1.2784 dst_clk=~dst_clk;
 wire receiver_fault=0,s_spi=0;
 `include "service1217.svh"
 initial begin
   side_fd=$fopen("output.txt","r");
   fd=$fopen("slots.txt","r");
   repeat(4)@(negedge clk);reset=0;
   while($fscanf(fd,"%d %d %d\n",g14,n,stamp)==3)begin
     while(ticks<stamp)@(negedge clk);
     if(ticks!=stamp)$fatal(1,"overlap");
     side_step=n==40?0:3;
     side_io();
   end
   if(done18[0]!=69 || done18[1]!=69)$fatal(1,"retire count");
   $display("PASS1218 both phases 69 receipts");
   $finish;
 end
endmodule

module crc1218_tb;
 bit clk,reset=1,ss=1,sck,mosi;
 always #1.2784 clk=~clk;
 wire ready,fault;
 wire [8:0] length;
 wire [7:0] value;
 bit [7:0] addr;
 nes_sink_spi165 sink(.clk(clk),.reset(reset),.enable(1'b1),
    .SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),.selected(),.miso(),
    .sn_address(addr),.sn_data(value),.packet_ready(ready),.packet_length(length),
    .ack_write(1'b0),.ack_index(4'b0),.ack_byte(8'b0),.ack_publish(1'b0),
    .map_progress(1'b0),.stop(1'b0),.accepting1186(1'b0),.fault(fault),.tr_retired(),
    .tr_gen(),.tr_op(),.put1186(),.abort1186(),.finish1186(),.close1187(),
    .owner1186(),.ordinal1186(),.index1186(),.data1186());
 integer fd,ok,n,b,j,count=0;
 reg [7:0] pkt[0:260];
 initial begin
   fd=$fopen("faults.txt","r");
   while($fscanf(fd,"%d %d",ok,n)==2)begin
     reset=1;#40;reset=0;#40;ss=0;#42.955;
     for(j=0;j<n;j++)begin
       if($fscanf(fd,"%h",pkt[j])!=1)$fatal(1,"short vector");
       for(b=7;b>=0;b--)begin
         mosi=pkt[j][b];#41.236;sck=1;#41.236;sck=0;
       end
     end
     #42.955;ss=1;#429.546;
     if(fault!==!ok || ready!==ok[0])$fatal(1,"E1 %d",count);
     if(ok)begin
       if(length!=n-3)$fatal(1,"length");
       for(j=0;j<n-3;j++)begin
         addr=j;#20;
         if(value!==pkt[j+1])$fatal(1,"alias %d",j);
       end
     end
     count++;
   end
   $display("PASS1218 E1 %0d",count);
   $finish;
 end
endmodule
