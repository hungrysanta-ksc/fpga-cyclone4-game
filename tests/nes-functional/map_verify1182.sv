// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module map_verify1182;
 reg clk=0, reset=1, stop=0, owned=1, start=0, rd=0, wr=0;
 always #5 clk=~clk;
 reg [15:0] old_page[0:767],new_page[0:767],lhs,rhs,gen,base_gen;
 reg [15:0] pair_old[0:1535],pair_new[0:1535];
 reg [7:0] bus_data,bytes[0:1535];
 reg [10:0] off;
 reg region;
 wire [9:0] index;
 wire request,sample,sealed_area,empty,complete,fault,verified,rejected;
 integer fd,g,side,variant,expect_pass,i,a,b,scan_reads=0,runs=0;
 reg [49:0] id;
 nes_direct1176 #(.ALLOW_EMPTY(1)) scanner(
  .clk(clk),.reset(reset),.stop(stop),.owned(owned),.start(start),
  .epoch(16'd37),.base_gen(base_gen),.generation(gen),.bank(gen[0]),
  .index(index),.request(request),.previous_word(lhs),.current_word(rhs),
  .begin_ready(1'b1),.byte_ready(1'b1),.snapshot_word(sample),.empty_seal(empty),
  .scanning(),.begin_valid(),.byte_valid(),.data(),.length(),.seal(sealed_area),
  .complete(complete),.fault(fault));
 nes_map_verify1182 checker_dut(clk,reset,stop,owned,start,sample,sealed_area,empty,id,
   index,rhs,rd,wr,off,bus_data,verified,rejected);
 always @(posedge clk)if(request)begin
  lhs<=old_page[index];rhs<=new_page[index];scan_reads<=scan_reads+1;
 end
 initial begin
  fd=$fopen("verify.txt","r");if(!fd)$fatal;
  repeat(3)@(negedge clk);reset=0;
  while($fscanf(fd,"%d %d %d %d",g,side,variant,expect_pass)==4)begin
   for(i=0;i<1536;i++)begin
    if($fscanf(fd,"%h %h",a,b)!=2)$fatal;
    pair_old[i]=a;pair_new[i]=b;
   end
   for(i=0;i<1536;i++)begin if($fscanf(fd,"%h",a)!=1)$fatal;bytes[i]=a;end
   gen=g;base_gen=g-2;
   for(integer part=0;part<2;part++)begin
    region=part;id={16'd37,base_gen,gen,gen[0],region};
    for(i=0;i<768;i++)begin
     old_page[i]=pair_old[part*768+i];new_page[i]=pair_new[part*768+i];
    end
    scan_reads=0;start=1;@(negedge clk);start=0;
    while(!complete && !fault)@(negedge clk);
    if(fault || scan_reads!=1536)$fatal(1,"source %d",g);
   end
   region=side-1;id={16'd37,base_gen,gen,gen[0],region};
   if(variant==3)id[1]=~id[1];
   if(variant==6)id[0]=~id[0];
   rd=1;@(negedge clk);rd=0;
   for(i=0;i<1536;i++)begin
    off=(variant==4 && i==101)?102:i;bus_data=bytes[i];wr=1;
    if(i==767 && variant==2)stop=1;
    @(negedge clk);wr=0;stop=0;
    if(verified)$fatal(1,"premature verification");
    if(variant==5 && i==1534)break;
    repeat(2)@(negedge clk);
   end
   repeat(2)@(negedge clk);
   if(verified!==expect_pass[0])$fatal(1,"result %d %d",g,variant);
   $display("RESULT %0d %0d",runs,verified?1:2);
   stop=1;@(negedge clk);stop=0;
   if(verified)$fatal;
   runs++;
  end
  $display("PASS readbacks=%0d",runs);$finish;
 end
endmodule
