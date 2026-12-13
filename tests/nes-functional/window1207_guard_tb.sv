// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module window1207_guard_tb;
 reg clk=0,reset=1,stop=0,start=0,seal=0,finished=0,map_put=0;
 always #5 clk=~clk;
 reg [15:0] generation=1;
 reg [10:0] word_at;
 reg [15:0] value;
 reg [23:0] cart_addr;
 reg cart_rd=1,cart_wr=1;
 reg [7:0] cart_in,pages[0:8191];
 wire [7:0] cart_out;
 wire cart_hit,source_free,busy,fault,cold,active,retired,writing,drained;
 `ifdef ROWS1208
 `include "window1208_checks.svh"
 nes_window1207 #(.ROW_BUFFER(1)) dut(
 `else
 nes_window1207 dut(
 `endif
 .valid_geometry(1'b1),.failed(1'b0),.groups(6'd1),
  .address(cart_addr),.read_n(cart_rd),.write_n(cart_wr),.din(cart_in),
  .dout(cart_out),.selected(cart_hit),.*);
 `include "window1207_bus.svh"
 integer i;
 reg [7:0] r;
 reg [39:0] held;
 task automatic begin_page(input integer g);
   begin
     wait(!busy);cycle();generation=g;start=1;cycle();start=0;
     for(i=0;i<33;i++)begin
       map_put=1;word_at=i==32?1024:i;value=16'h20a5+g;cycle();
     end
     map_put=0;finished=1;seal=1;cycle();seal=0;
     if(!source_free)$fatal(1,"release");
   end
 endtask
 task automatic cancel;
   begin
     stop=1;cycle();stop=0;finished=0;
     if(fault || source_free || dut.check_map.usable!=0 || writing)$fatal(1,"stop");
   end
 endtask
 initial begin
   for(i=0;i<8192;i++)pages[i]=0;
   for(i=0;i<33;i++)begin
     {pages[2*(i==32?1024:i)+1],pages[2*(i==32?1024:i)]}=16'h20a6;
     {pages[4096+2*(i==32?1024:i)+1],pages[4096+2*(i==32?1024:i)]}=16'h20a7;
   end
   repeat(3)cycle();reset=0;
   begin_page(1);wait(dut.tail==3);cycle();fetch('h6069,r);held=dut.records[0];
   repeat(1500)cycle();
   if(!r || dut.tail!=128 || dut.length!=3 || held!==dut.records[0])$fatal(1,"overwrite %h %d %d %h %h",r,dut.tail,dut.length,held,dut.records[0]);
   fetch('h410000,r);send('h606a,1);
   if(!fault || active)$fatal(1,"short read accepted");
   cancel();
   begin_page(1);wait(dut.tail==5);cycle();start=1;cycle();start=0;
   if(!fault || active)$fatal(1,"overlap");
   cancel();
   begin_page(1);wait(dut.tail==10);cycle();send('h6062,1);
   if(!fault || active)$fatal(1,"early ack");
   cancel();
   begin_page(1);wait(dut.check_map.backwards);cycle();
   `ifdef ROWS1208
   dut.compact.rows.scratch[0]=10'h055;
   `else
   dut.full.page[0]=16'h1234;
   `endif
   wait(fault);cycle();if(active)$fatal(1,"corrupt page");
   cancel();
   `ifdef ROWS1208
   extra_checks();
   `endif
   begin_page(1);consume_all(905);finished=0;
   if(!active || busy || fault)$fatal(1,"reseed1");
   begin_page(2);wait(dut.tail==17);cycle();cancel();
   if(!active)$fatal(1,"changed visible page");
   begin_page(2);consume_all(906);finished=0;
   begin_page(1);consume_all(905);finished=0;
   if(!active || busy || fault || dut.check_map.usable!=3)$fatal(1,"reseed2");
   $display("PASS1207 guards");$finish;
 end
 initial begin #5000000;$fatal(1,"timeout");end
endmodule
