// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module side1177;
 reg clk=0,reset=0,stop=0,seed=0,begin_frame=0,row_valid=0,late_change=0,seal=0,ack=0;
 reg [22:0] seed_word;
 reg [15:0] generation,ack_generation;
 reg [31:0] seed_serial;
 reg seed_active=0;
 reg [167:0] template_scroll;
 reg [7:0] y,count;
 reg [8:0] x;
 reg [2:0] fine;
 reg [5:0] group_count;
 reg changed,patch,invalid;
 reg [48:0] records[0:27],record_data,v;
 wire [4:0] record_addr;
 wire write_byte,issue,ready,approved,fault;
 wire [7:0] addr,value;
 wire [6:0] slot;
 wire [20:0] key;
 nes_side1177 dut(.*);
 integer cycles=0,base,fd,sz,rc,t,col,fx,j,mode,nout,plans,found,when_ready;
 reg [167:0] prior;
 always #5 clk=~clk;
 always @(posedge clk)begin
  cycles++;
  record_data<=records[record_addr];
  if(cycles>500000)$fatal(1,"timeout");
 end
 always @(negedge clk)if(!reset&&!stop&&!fault)begin
  if(write_byte)begin
   if(addr!==nout[7:0]||nout>=137)$fatal(1,"output order");
   if(!mode)$display("BYTE %d %d %h",generation,addr,value);
   if(addr>=116)prior[(addr-116)*8+:8]=value;
   nout++;
  end
  if(issue)begin
   if(!mode)$display("PLAN %d %d %d %d",generation,slot,key[12:0],key[20:13]);
   plans++;
  end
  if(ready&&!found)begin
   found=1;when_ready=cycles-base;
  end
 end
 task automatic preload;
  begin
   fd=$fopen("seed.txt","r");
   if($fscanf(fd,"%d %d",sz,seed_serial)!=2)$fatal(1,"seed");
   reset=1;repeat(3)@(negedge clk);reset=0;
   for(int i=0;i<sz;i++)begin
    if($fscanf(fd,"%h",seed_word)!=1)$fatal(1,"seed key");
    seed=1;@(negedge clk);
   end
   seed=0;$fclose(fd);
  end
 endtask
 task automatic frame(input integer g);
  begin
   generation=g;ack_generation=g;
   fd=$fopen($sformatf("capture%0d.txt",g),"r");
   found=0;nout=0;plans=0;
   for(int k=0;k<21;k++)if($fscanf(fd,"%h",template_scroll[k*8+:8])!=1)$fatal(1,"scroll");
   if(g==957)begin
    if(prior!==template_scroll)$fatal(1,"retained scroll");
    template_scroll=prior;
   end
   begin_frame=1;@(negedge clk);begin_frame=0;
   for(int k=0;k<224;k++)begin
    rc=$fscanf(fd,"%d %d %d %d %d %d %d %d %d %d",t,y,patch,invalid,group_count,changed,fine,col,fx,count);
    if(rc!=10||k!=y||count>28)$fatal(1,"line");
    x=col*8+fx;
    if(k==222&&mode==1)x=x^1;
    for(j=0;j<count;j++)begin
     if($fscanf(fd,"%h",v)!=1)$fatal(1,"record");
     if(k==169)records[j]=v;
     if(k>169&&records[j]!==v)late_change=1;
    end
    if(k==169&&mode==2)records[0][45:38]=0;
    if(k==221&&mode==3)late_change=1;
    if(k==222&&mode==4)invalid=1;
    if(k==169)base=cycles;
    row_valid=1;@(negedge clk);row_valid=0;late_change=0;
    // All real line gaps exceed 5333 host clocks. Collapse idle clocks
    // only before allocation and after the last speculative write.
    if(k==169)begin
     repeat(100)@(negedge clk);
     if(mode==5)begin
      stop=1;@(negedge clk);stop=0;
     end
     repeat(5232)@(negedge clk);
     if(!mode&&(!ready||!found||nout!=137))$fatal(1,"missed next line %d %d",nout,fault);
    end
    if(!mode&&fault)$fatal(1,"fault at %d g=%d",k,g);
    if(approved)$fatal(1,"early approval");
   end
   $fclose(fd);
   if(mode==6)ack_generation=g-1;
   if(mode==7)generation=g+1;
   if(mode==8)begin stop=1;@(negedge clk);stop=0;end
   seal=1;@(negedge clk);seal=0;
   if(mode!=0&&mode!=6)begin
    if(!fault||approved||ready)$fatal(1,"veto %d",mode);
   end else begin
    if(!approved||!found||nout!=137)$fatal(1,"seal");
    ack=1;@(negedge clk);ack=0;
    if(fault!=(mode==6)||approved||ready)$fatal(1,"ack");
    if(!mode)$display("SIDE %d %d %d %d",g,when_ready,plans,dut.used);
   end
  end
 endtask
 initial begin
  repeat(2)@(negedge clk);
  for(mode=0;mode<=8;mode++)begin
   preload();frame(956);
   if(!mode)frame(957);
  end
  $display("PASS SIDE1177 guards=8");
  $finish;
 end
endmodule
