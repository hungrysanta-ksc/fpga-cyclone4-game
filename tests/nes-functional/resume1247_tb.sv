// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module resume1247_tb;
 reg clk=0,reset=1,stop=0,start=0,seal=0,finished=0,map_put=0;
 always #5 clk=~clk;
 reg [15:0] generation=1,cold_owner=0;
 reg cold_commit=0,proof_valid=0;
 reg [11:0] proof_offset;
 reg [7:0] proof_byte;
 wire proof_take;
 reg [10:0] word_at;
 reg [15:0] value;
 reg [23:0] cart_addr=0;
 reg cart_rd=1,cart_wr=1;
 reg [7:0] cart_in,pages[0:12287],sram[0:8191];
 reg [26:0] words[0:2870];
 wire [7:0] cart_out;
 wire cart_hit,source_free,busy,fault,cold,active,retired,writing,drained;
 wire hreq,hwe,permit,bad;
 wire [7:0] hdata;
 wire [12:0] haddr;
 wire [15:0] ref_gen;
 reg [2:0] beats=0;
 wire hdone=hreq && beats==3;
 wire [7:0] hrdata=sram[haddr];
 integer ticks=0;
 always @(posedge clk)begin
   ticks<=ticks+1;
   if(!reset&&!stop&&(bad||fault)&&!cold_commit)$fatal(1,"bad=%b fault=%b row=%d pos=%h rec=%h expected=%h count=%d",bad,fault,dut.rows_ready,dut.pos,dut.record,dut.expected,dut.resume.count);
   if(dut.proof_req && (hwe || dut.compact.row_req))$fatal(1,"collision");
   if(ticks>1200000)$fatal(1,"timeout");
   if(!hreq||hdone)beats<=0;else beats<=beats+1;
   if(hdone&&hwe)sram[haddr]<=hdata;
 end
 nes_window1207 #(.ROW_BUFFER(1)) dut(
 .valid_geometry(1'b1),.failed(1'b0),.groups(6'd29),
 .address(cart_addr),.read_n(cart_rd),.write_n(cart_wr),.din(cart_in),
 .dout(cart_out),.selected(cart_hit),.*);
 `include "window1207_bus.svh"
 integer i,j,t;
 task automatic restart;
  begin stop=1;cycle();stop=0;finished=0;cold_commit=0;proof_valid=0;
   if(permit||bad||active||dut.check_map.usable!=0)$fatal(1,"stale");end
 endtask
 task automatic feed(input integer g);
  begin
   wait(!busy);cycle();finished=0;generation=g;start=1;cycle();start=0;
   for(i=0;i<29;i++)begin
    for(j=0;j<33;j++)begin
     {word_at,value}=words[(g-1)*957+33*i+j];map_put=1;cycle();
    end
    map_put=0;#1;
    if(i<28)repeat(2200)cycle();
    if(fault||bad)$fatal(1,"fault %d %d",g,i);
   end
   finished=1;seal=1;t=ticks;cycle();seal=0;
   if(!source_free)$fatal(1,"source");
   $display("STAGED gen=%0d lag=%0d",g,ticks-t);
  end
 endtask
 task automatic confirm(input integer g,input integer corrupt);
  integer k,begin_tick;
  begin
   wait(dut.publish||fault||bad);cycle();
   if(fault||bad||!cold||permit||dut.tail!=4096)$fatal(1,"incomplete");
   if(corrupt==1)sram[{dut.target,12'h040}]=~sram[{dut.target,12'h040}];
   begin_tick=ticks;
   for(k=0;k<4096;k++)begin
    if(corrupt==3 && k==4095)break;
    if(k%192==0)repeat(2)cycle();
    proof_offset=(corrupt==2 && k==4095)?4094:k;
    proof_byte=pages[(g-1)*4096+k];proof_valid=1;
    #1;while(!proof_take)cycle();
    if(hrdata!==proof_byte && corrupt!=1)$fatal(1,"wrong byte %d",k);
    cycle();proof_valid=0;
   end
   #1;
   if(dut.resume.checked_bank!==(corrupt==0))$fatal(1,"map mismatch %d",g);
   $display("READBACK gen=%0d fault=%0d clocks=%0d",g,corrupt,ticks-begin_tick);
   cold_owner=g;cold_commit=1;cycle();cold_commit=0;
   if(corrupt)begin if(permit||!bad)$fatal(1,"tamper");end
   else if(!retired||permit!=(g==2))$fatal(1,"not retired %d",g);
  end
 endtask
 initial begin
  $readmemh("pages.hex",pages);$readmemh("words.hex",words);
  repeat(4)cycle();reset=0;
  feed(1);cold_owner=1;cold_commit=1;cycle();if(!bad||permit)$fatal(1,"early");
  restart();feed(1);wait(dut.publish);cycle();
  proof_offset=0;proof_byte=pages[0];proof_valid=1;repeat(9)cycle();
  if(dut.resume.seen!=2||permit)$fatal(1,"partial");
  restart();if(dut.resume.seen!=0)$fatal(1,"stale offset");
  feed(1);confirm(1,1);
  restart();feed(1);confirm(1,2);
  restart();feed(1);confirm(1,3);
  restart();feed(1);confirm(1,0);restart();
  feed(1);confirm(1,0);feed(2);confirm(2,0);
  if(dut.check_map.usable!==3||active)$fatal(1,"pair");
  feed(3);if(cold||!permit)$fatal(1,"re-entry");
  consume_all(907);
  if(busy||fault||!active||bad||dut.prior[1]!==3||dut.check_map.usable!==3)$fatal(1,"direct");
  $display("PASS1247 banks=2 direct=907 records=%0d",dut.tail);
  restart();$finish;
 end
endmodule
