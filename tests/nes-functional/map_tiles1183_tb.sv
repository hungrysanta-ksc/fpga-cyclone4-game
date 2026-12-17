// SPDX-License-Identifier: MIT
`timescale 1ps/1ps
module map_tiles1183_tb;
 parameter integer PHASE_PS=0;
 reg clk=0,mem_clk=0,reset=1,stop=0;
 always #23280 clk=~clk;
 initial begin #(PHASE_PS);forever #2976 mem_clk=~mem_clk;end
 integer core_cycles=0, grants=0, core_returns=0;
 reg [7:0] chr[0:131071];
 reg [15:0] GEN=0;
 reg plan_valid=0,plan_permit=1;
 wire tile_plan_ready;
 reg [1:0] plan_kind;
 reg [9:0] plan_slot;
 reg [13:0] plan_tag;
 reg [47:0] rows;
 reg [7:0] mask,altmask;
 reg [111:0] alt;
 `include "source.svh"
 assign tr=1'b1;
 always @(posedge clk) begin
  core_cycles<=core_cycles+1;
  if(mem_request&&mem_ready)grants<=grants+1;
  if(core_response)core_returns<=core_returns+1;
  if(!reset && (mem_error || core_error || tile_fault))$fatal(1,"ROM fault");
 end
 integer fd,logf,n,k,s,t,m,len,i,v,g,base,seen=0,read0,core0;
 reg [7:0] golden[0:31];
 initial begin
  $readmemh("chr.hex",chr);fd=$fopen("tiles.txt","r");logf=$fopen("ready.txt","w");
  repeat(12)@(negedge clk); reset=0;
  while($fscanf(fd,"%d %d %d %d %d %d",g,k,s,t,m,len)==6) begin
   if(g!=GEN) begin GEN=g;base=core_cycles;read0=grants;core0=core_returns;end
   plan_kind=k;plan_slot=s;plan_tag=t;mask=m;altmask=0;alt=0;
   for(i=0;i<16;i++)begin n=$fscanf(fd,"%d",v);rows[i*3+:3]=v;end
   for(i=0;i<8;i++)begin n=$fscanf(fd,"%d",v);altmask[i]=v!=65535;alt[i*14+:14]=v;end
   for(i=0;i<len;i++)begin n=$fscanf(fd,"%d",v);golden[i]=v;end
   while(!tile_plan_ready)@(negedge clk);
   plan_valid=1;@(negedge clk);plan_valid=0;
   for(i=0;i<len;i++)begin
    while(!tv)@(negedge clk);
    if(tile_generation!=GEN || tile_slot!=s || tile_index!=i || tile_data!==golden[i])
      $fatal(1,"tile g=%0d slot=%0d index=%0d got=%02x expected=%02x",g,s,i,tile_data,golden[i]);
    @(negedge clk);
   end
   $fdisplay(logf,"%0d %0d %0d %0d %0d %0d",g+904,k,s,core_cycles-base,grants-read0,core_returns-core0);
   seen=seen+1;
  end
  if(GEN!=71 || !seen)$fatal;
  $fclose(logf);$display("PASS TILES %0d",seen);$finish;
 end
 initial begin repeat(300) #1000000000;$fatal(1,"timeout");end
endmodule
