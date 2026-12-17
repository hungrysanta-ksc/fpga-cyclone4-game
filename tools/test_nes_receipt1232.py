# SPDX-License-Identifier: MIT
"""Clock real SPI pins through the ARM reservation windows, including D0..D3."""
from pathlib import Path
import sys
import test_nes_handoff1231 as parent
from replay_nes_receipt1232 import ROOT,EARLY,RETRY,RECEIPT,FIRST

# Delays are in master clocks, not Cortex-M instructions. Select a
# predictable row-prefix aperture, then always obey the actual ready bit.
HOST=r"""
 integer origin32;
 task automatic until32(input integer when32);
   begin
     if(cycles-origin32>when32)$fatal(1,"late SPI start %d",cycles-origin32);
     while(cycles-origin32<when32)@(negedge clk);
   end
 endtask
 task automatic io32(input integer op,input integer len,input integer arg);
   integer n;
   begin
     start14=cycles;
     xfer14(op,len,arg);
     $fdisplay(logfd,"I %0d %0d %0d %0d %0d %0d %0d",g14,j14,op,len,start14,cycles,tries26);
     if(op==209)for(n=1;n<len;n++)$fdisplay(logfd,"Y %h",reply14[n]);
   end
 endtask
 initial begin
   wait(!reset);
   for(count26=970;count26<=975;count26++)begin
     wait(live && g==count26);
     origin32=base;
     g14=count26;
     tries26=0;
     j14=0;
     until32(FIRST32);
     io32(208,8,0);
     for(j14=0;j14<5;j14++)begin
       if(j14==4)begin
         if(!reply14[2][1])$fatal(1,"no prepare");
         repeat(1792)@(negedge clk);
         io32(211,8,g14-969);
         repeat(1280)@(negedge clk);
         io32(208,8,0);
       end
       tries26=0;
       while(!reply14[2][0])begin
         tries26++;
         if(j14==0 || tries26>10)$fatal(1,"missed input window");
         if(j14==1)begin
           if(tries26==1)service28(1);
           if(tries26==3)service28(3);
           until32(RECEIPT32+tries26*11400);
         end else repeat(1280)@(negedge clk);
         io32(208,8,0);
       end
       if({reply14[3],reply14[4]}!==blocks14[15:0])$fatal(1,"status token");
       off14={reply14[5][0],reply14[6]};
       if(off14<1 || off14>256)$fatal(1,"size");
       if(j14==0)until32(221900);
       else repeat(1664)@(negedge clk);
       io32(209,off14+3,0);
       if(j14==0)until32(245620);
       else repeat(9216)@(negedge clk);
       io32(210,8,blocks14);
       blocks14++;
       if(j14==0)until32(RECEIPT32-1288);
       else repeat(1280)@(negedge clk);
       io32(208,8,0);
       if({reply14[3],reply14[4]}!==blocks14[15:0])$fatal(1,"bad retirement");
     end
     $display("PIN1226 %d %d",count26,cycles);
   end
   if(retired28!=6 || out_fault)$fatal(1,"retirement");
   host_done=1;
 end
"""


def inputs(wd,b):
    parent.inputs(wd,b)
    p=wd/"sram1211_input.svh"
    s=p.read_text()
    start=s.index(' initial begin\n   jobs=$fopen("host.txt"')
    end=s.index("   host_done=1;\n end",start)+len("   host_done=1;\n end")
    s=s[:start]+HOST.replace("FIRST32",str(FIRST)).replace("RECEIPT32",str(RECEIPT))+s[end:]
    s=parent.prior.patch(s,("ss14=0;#200000;","ss14=0;#11214286;"),
        ("#200000;ss14=1;#2000000;bytes14","#24178572;ss14=1;bytes14"),
        ("2998 : 1698" if parent.prior.CPU.name=="cpu01" else "1698 : 1698",
         f"{RETRY if parent.prior.CPU.name=='cpu01' else EARLY} : {EARLY}"),
        ("cycles-t>6400","cycles-t>6500"))
    p.write_text(s)


if __name__=="__main__":
    parent.prior.ROOT=ROOT
    parent.prior.ELF=parent.ELF
    parent.prior.inputs=inputs
    parent.prior.run()
