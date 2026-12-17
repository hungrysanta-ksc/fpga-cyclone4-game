// SPDX-License-Identifier: MIT
 wire stop1211=cart_stop;
 wire qmem_req,qmem_we,src_valid,src_ready,host_valid,qmem_fault;
 wire [12:0] qmem_addr;
 wire [7:0] qmem_wdata;
 wire [95:0] src_data,host_data;
 reg dst_clk=0;
 // 84 MHz sink at 21.477 MHz source (scaled timescale).
 always #1.2784 dst_clk=~dst_clk;
 `include "sram1211_model.svh"
 nes_native_queue1191 fifo1211(.src_clk(clk),.host_ready(1'b1),.*);
 reg [95:0] expected1211[0:4095];
 integer pushed=0,popped=0,peak_records=0;
 always @(posedge clk)if(!reset)begin
   if(qmem_fault)$fatal(1,"queue CRC");
   if(src_valid && src_ready)begin
     expected1211[pushed%4096]=src_data;
     pushed++;
     if(pushed-popped>peak_records)peak_records=pushed-popped;
     if(peak_records>=4096)$fatal(1,"test FIFO");
   end
 end
 always @(posedge dst_clk)if(host_valid)begin
   if(popped>=pushed || expected1211[popped%4096]!==host_data)
     $fatal(1,"record %d %h != %h",popped,expected1211[popped%4096],host_data);
   popped++;
 end
