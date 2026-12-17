// SPDX-License-Identifier: MIT
`timescale 1ps/1ps
module residency1205_tb;
 parameter integer PHASE_PS=0, CONTEST=1;
 bit clk,mem_clk,stop,reset=1;
 always #23280 clk=~clk;
 initial begin #(PHASE_PS);forever #2976 mem_clk=~mem_clk;end
 integer core_cycles=0,grants=0,core_returns=0,chr_grants=0,waits=0;
 reg [7:0] chr[0:131071];
 reg [15:0] GEN=0;
 wire plan_valid,tile_plan_ready;
 wire plan_permit=1;
 reg [1:0] plan_kind;
 reg [9:0] plan_slot;
 reg [13:0] plan_tag;
 reg [47:0] rows;
 reg [7:0] mask,altmask;
 reg [111:0] alt;
 `include "source.svh"
 assign tr=1'b1;
 bit begin_frame,owned,finish,ack,ack_bank,descriptor;
 bit [31:0] ticket,ack_ticket;
 wire ready,done,target,waiting,fault,active;
 nes_residency1205 filter(.canonical(rows==48'hff6b646d2240 && altmask==0),
   .kind(plan_kind),.slot(plan_slot),.tag(plan_tag),.plan_ready(tile_plan_ready),
   .last_byte(tv && tr && tile_index+6'd1==tile_length),.issue(plan_valid),.*);
 integer fd,logf,n,k,s,t,m,len,i,v,g,base,read0,core0,c0,w0,st,bank,count,j,at,issue_count=0;
 reg [7:0] golden[0:31];
 always @(posedge clk) begin
  core_cycles<=core_cycles+1;
  if(mem_request&&mem_ready)begin
   grants<=grants+1;
   if(mem_address[21])chr_grants<=chr_grants+1;
  end
  if(source.shared_req&&!source.shared_ready)waits<=waits+1;
  if(core_response)core_returns<=core_returns+1;
  if(plan_valid && tile_plan_ready)issue_count<=issue_count+1;
  if(!reset && (mem_error||core_error||tile_fault||fault))$fatal(1,"ROM or slot fault g=%d",GEN);
 end
 task automatic tick;@(negedge clk);endtask
 initial begin
  $readmemh("chr.hex",chr);fd=$fopen("demands.txt","r");logf=$fopen("tiles.txt","w");
  repeat(12)tick();reset=0;
  while($fscanf(fd,"%d %d %d %d",st,g,bank,count)==4)begin
   if(g==905)begin reset=1;repeat(12)tick();reset=0;end
   while(!ready)tick();
   GEN=g;ticket=ticket+1;owned=1;begin_frame=1;
   base=core_cycles;read0=grants;core0=core_returns;c0=chr_grants;w0=waits;
   tick();begin_frame=0;
   if(bank!=target)$fatal(1,"bank selection %d",g);
   for(j=0;j<count;j++)begin
    if($fscanf(fd,"%d %d %d %d %d",k,s,t,m,len)!=5)$fatal(1,"short plan");
    plan_kind=k;plan_slot=s;plan_tag=t;mask=m;altmask=0;alt=0;
    for(i=0;i<16;i++)begin n=$fscanf(fd,"%d",v);rows[i*3+:3]=v;end
    for(i=0;i<8;i++)begin n=$fscanf(fd,"%d",v);altmask[i]=v!=65535;alt[i*14+:14]=v;end
    for(i=0;i<len;i++)begin n=$fscanf(fd,"%d",v);golden[i]=v;end
    at=issue_count;descriptor=1;i=0;
    while(!done)begin
     if(tv)begin
      if(tile_generation!=GEN||tile_slot!=s||tile_kind!=k||tile_index!=i||tile_length!=len||tile_data!==golden[i])
        $fatal(1,"tile g=%d slot=%d byte=%d",g,s,i);
      if(i==0)$fwrite(logf,"T %0d %0d %0d %0d ",st,g,k,s);
      $fwrite(logf,"%02x",tile_data);i=i+1;
     end
     tick();
    end
    if(issue_count!=at)begin
     if(issue_count!=at+1 || i!=len)$fatal(1,"incomplete tile");
     $fdisplay(logf," %0d",core_cycles-base);
    end else if(i!=0)$fatal(1,"spurious data");
    descriptor=0;tick();
   end
   finish=1;tick();finish=0;owned=0;
   if(!waiting)$fatal(1,"missing barrier");
   $fdisplay(logf,"F %0d %0d %0d %0d %0d %0d %0d %0d",st,g,bank,core_cycles-base,
             grants-read0,chr_grants-c0,core_returns-core0,waits-w0);
   ack=1;ack_ticket=ticket-1;ack_bank=target;tick();
   if(!waiting)$fatal(1,"stale ACK");
   ack_ticket=ticket;ack_bank=active;tick();
   if(!waiting)$fatal(1,"wrong bank");
   ack_bank=target;tick();ack=0;
   if(!ready || bank!=active)$fatal(1,"retire");
  end
  if(g!=975 || issue_count==0)$fatal(1,"missing data");
  $fclose(logf);
  // Warm both banks with the same canonical tag. Abort after staging it
  // again in the inactive bank, then require a miss despite a late ACK.
  for(j=0;j<7;j++)begin
   while(!ready)tick();
   ticket=ticket+1;GEN=GEN+1;owned=1;begin_frame=1;tick();begin_frame=0;
   plan_kind=1;plan_slot=0;plan_tag=13;mask=j>=3?8'h0f:8'hff;
   rows=48'hff6b646d2240;altmask=0;at=issue_count;
   descriptor=1;while(!done)tick();descriptor=0;tick();
   if((issue_count==at)!=(j==2 || j==5))$fatal(1,"bad tag/mask hit %d",j);
   finish=1;tick();finish=0;owned=0;
   if(!waiting)$fatal(1,"early retirement");
   ack_ticket=ticket;ack_bank=target;ack=1;stop=(j==5);tick();ack=0;
   if(stop && (ready||waiting))$fatal(1,"STOP lost");
   stop=0;
  end
  $display("PASS1205");$finish;
 end
 initial begin repeat(50) #1000000000;$fatal(1,"timeout");end
endmodule
