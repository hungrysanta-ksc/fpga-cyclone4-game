// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module direct_pages1176;
 reg clk=0,reset=1,stop=0,start=0,owned=1;
 always #5 clk=~clk;
 reg [15:0] old_page[0:767],new_page[0:767],lhs,rhs,gen;
 reg [7:0] expected[0:263];
 wire [9:0] addr;
 wire [11:0] length;
 wire [7:0] data;
 wire request,claim,valid,seal,complete,fault,scanning;
 integer step=0,reads,got,fd,idx,n,kind,value,cases=0,accepted=0,refused=0;
 wire grant=step%5!=1, take=step%7>=3;
 nes_direct1176 dut(.clk(clk),.reset(reset),.stop(stop),.owned(owned),.start(start),
  .epoch(16'd37),.base_gen(gen-16'd2),.generation(gen),.bank(gen[0]),
  .scanning(scanning),.request(request),.index(addr),.previous_word(lhs),.current_word(rhs),
  .begin_valid(claim),.begin_ready(grant),.byte_valid(valid),.byte_ready(take),
  .data(data),.length(length),.seal(seal),.complete(complete),.fault(fault));
 always @(posedge clk)begin
  step<=step+1;
  if(request)begin
   lhs<=old_page[addr];rhs<=new_page[addr]^((kind==2&&reads==1535)?16'h0001:16'h0000);
   reads<=reads+1;
  end
  if(claim&&(n==0||length!=n||reads!=1536))$fatal(1,"bad claim %d",cases);
  if(valid&&take)begin
   if(got>=n||data!==expected[got])$fatal(1,"bytes case=%d at=%d",cases,got);
   got<=got+1;
  end
  if(seal&&(n==0||got!=n))$fatal(1,"short seal");
  if(step>800000)$fatal(1,"timeout");
 end
 initial begin
  fd=$fopen("pages.txt","r");
  if(!fd)$fatal(1,"missing vectors");
  repeat(5)@(negedge clk);
  reset=0;
  while($fscanf(fd,"%d %d %d",gen,n,kind)==3)begin
   for(idx=0;idx<768;idx++)if($fscanf(fd,"%h %h",old_page[idx],new_page[idx])!=2)$fatal(1,"short page");
   for(idx=0;idx<n;idx++)if($fscanf(fd,"%h",expected[idx])!=1)$fatal(1,"short reference");
   got=0;reads=0;start=1;@(negedge clk);start=0;
   while(!fault&&!complete)begin
    @(negedge clk);
    if(kind==1&&reads==1200)gen=gen+2;
    if(kind==3&&reads==1200)owned=0;
   end
   if(n==0)begin
    if(!fault||got||complete)$fatal(1,"bad rejection");
    refused++;
   end else begin
    if(fault||got!=n||!complete)$fatal(1,"lost case %d",cases);
    accepted++;
   end
   cases++;
   stop=1;@(negedge clk);stop=0;owned=1;
   if(request||valid||seal||claim||fault||complete)$fatal(1,"stale");
  end
  $display("PASS pages=%0d accepted=%0d refused=%0d",cases,accepted,refused);
  $finish;
 end
endmodule
