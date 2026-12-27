// SPDX-License-Identifier: MIT
// Compress the inactive PPU cycles but retain every qualified slot in order.
// busy is a synthetic bank hold of N fields from each admitted start.
module tb_phase1425;
 bit clk,reset,ppu_ce,fetch,available;
 logic [8:0] scanline,dot;
 wire admit;
 wire started=admit && !reset && available && scanline==7 && dot==257;
 nes_sprite_phase1425 dut(.*);
 integer slots[420:1450];
 bit hero[420:1450];
 task automatic tick(input integer line,pos,input bit ce,obj);
  scanline=line;dot=pos;ppu_ce=ce;fetch=obj;
  #2;
  if((line!=7 || pos!=257) && admit!==ce)$fatal(1,"suppressed non-start");
  if(!ce && started)$fatal(1,"start without CE");
  clk=1;#2;clk=0;
 endtask
 task automatic schedule(input integer stride,delay);
  integer next_ok,seen,hidden,stalls,total,prev,f,n,streak,longest;
  bit last_hero,skip;
  reset=1;available=0;tick(0,1,0,0);reset=0;
  next_ok=420+delay;seen=0;hidden=0;stalls=0;total=0;prev=0;longest=0;streak=0;
  for(f=420;f<=1450;f=f+1)begin
   tick(0,1,1,0);
   tick(7,256,1,0);
   available=(f>=next_ok);
   tick(7,257,0,0);
   scanline=7;dot=257;ppu_ce=1;#1;skip=!admit;
   if(available && skip)begin
    if(stride==1 || stride==3)$fatal(1,"naturally alternating cadence blocked");
    if(f<806 || f>870)$fatal(1,"phase change outside hit at %d",f);
    stalls++;
   end
   if(started)begin
    if(prev>0 && f-prev>stride+1)$fatal(1,"multiple blocked opportunities");
    prev=f;total++;next_ok=f+stride;
    if(f>=806 && f<870)begin
     if(hero[f])seen++;else hidden++;
     streak=(streak && last_hero==hero[f]) ? streak+1:1;
     if(streak>longest)longest=streak;
     last_hero=hero[f];
    end
   end
   tick(7,257,1,0);
   for(n=0;n<slots[f];n=n+1)begin
    tick(7+(n/8)*16,261+(n%8)*8,0,1);
    tick(7+(n/8)*16,261+(n%8)*8,1,1);
   end
   tick(231,261,1,1);
   tick(247,261,1,1);
  end
  if(!seen || !hidden || longest>8)$fatal(1,"alias persists %d %d %d",seen,hidden,longest);
  if(stride==1 && total!=1031)$fatal(1,"full-rate loss");
  $display("JH stride=%0d phase=%0d accepted=%0d skips=%0d visible=%0d hidden=%0d longest=%0d",stride,delay,total,stalls,seen,hidden,longest);
 endtask
 initial begin
  @MARKS@
  for(integer stride=1;stride<=4;stride=stride+1)
   for(integer d=0;d<stride;d=d+1)schedule(stride,d);
  $display("PASS JH OAM phase guard 10 schedules");$finish;
 end
endmodule
