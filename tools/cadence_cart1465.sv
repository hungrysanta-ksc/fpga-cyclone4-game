// SPDX-License-Identifier: MIT
module cadence1465;
 bit clk,reset,tap_ce,ready;
 bit [8:0] scanline,cycle;
 bit [7:0] native_display_mask;
 always #5 clk=!clk;
 task tick;@(negedge clk);endtask
 wire capture_begin611;
 @FILTER@
 assign capture_begin611=ready && tap_ce && scanline==7 && cycle==257 && !defer1465;
 bit accepted;
 task automatic frame(input byte mask,input bit take,input bit split);
  scanline=7;cycle=257;tap_ce=1;ready=take;native_display_mask=mask;
  #1;accepted=capture_begin611;
  if(!take && accepted)$fatal(1,"busy");
  tick();
  scanline=8;cycle=1;tick();
  if(split)native_display_mask=0;
  scanline=144;tick();scanline=232;native_display_mask=0;tick();
 endtask
 bit prev;
 integer count,edges,free_at;
 initial begin
  for(integer stride=1;stride<=4;stride++)for(integer phase=0;phase<stride;phase++)begin
   reset=1;tick();reset=0;
   repeat(4)frame(30,1,0);
   count=0;edges=0;free_at=phase;
   for(integer i=0;i<30;i++)begin
    frame(i%2?30:6,i>=free_at,0);
    if(accepted)begin
     if(count && prev!=i[0])edges++;
     count++;
     prev=i[0];free_at=i+stride;
    end
   end
   if(edges!=count-1 || count<6 || (stride==1 && count!=30))$fatal(1,"alternation %d %d %d",stride,phase,edges);
   $display("PASS cadence stride=%0d phase=%0d count=%0d edges=%0d",stride,phase,count,edges);
   repeat(6)begin frame(30,1,0);if(!accepted)$fatal(1,"restore");end
   repeat(6)begin frame(6,1,0);if(!accepted)$fatal(1,"steady");end
   repeat(3)frame(30,1,0);frame(6,0,0);frame(30,1,0);
   if(!accepted)$fatal(1,"single pulse");
   for(integer j=0;j<32;j++)begin
    frame(j%2?30:6,1,j%2);
    if(!accepted)$fatal(1,"split");
   end
   reset=1;tick();reset=0;
   for(integer j=0;j<32;j++)begin
    frame(j%2?31:30,1,0);
    if(!accepted)$fatal(1,"grayscale");
   end
  end
  $finish;
 end
endmodule
