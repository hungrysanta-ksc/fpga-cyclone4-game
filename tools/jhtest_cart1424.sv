// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module jhtest_cart1424;
 bit clk,reset,ce,irem,checkpoint,state_write,write_cpu,preview_write;
 bit [9:0] state_reg;
 bit [2:0] state_lane;
 bit [63:0] state_word;
 bit [15:0] cpu;
 bit [7:0] data;
 bit [13:0] ppu,lookahead;
 wire [19:0] prg;
 wire [17:0] chr,predicted_chr;
 wire nt_page,irq;
 wire [7:0] state_byte;
 jh1424 dut(.*);
 always #5 clk=!clk;
 task automatic step;
   @(posedge clk);#1;
 endtask
 task automatic write_reg(input int a,v);
   cpu=a;data=v;write_cpu=1;ce=1;step();write_cpu=0;ce=0;
 endtask
 task automatic tick;
   ce=1;step();ce=0;
 endtask
 task automatic check_bank(input int slot,bank);
   cpu='h83b6+8192*slot;#1;
   if(prg!==(8192*bank+'h3b6))$fatal(1,"PRG irem=%d slot=%d bank=%d actual=%h",irem,slot,bank,prg);
 endtask
 task automatic save_words(output bit [63:0] ctl,pages);
   checkpoint=1;
   for(int i=0;i<8;i++)begin
     state_lane=i;state_reg=32;#1;
     if($isunknown(state_byte))$fatal(1,"unknown control byte");
     ctl[8*i+:8]=state_byte;
     state_reg=33;#1;
     if($isunknown(state_byte))$fatal(1,"unknown page byte");
     pages[8*i+:8]=state_byte;
   end
   checkpoint=0;
 endtask
 task automatic load_words(input bit [63:0] ctl,pages);
   reset=1;step();reset=0;checkpoint=1;state_write=1;
   state_reg=32;state_word=ctl;step();state_reg=33;state_word=pages;step();
   state_write=0;checkpoint=0;
 endtask
 bit [63:0] saved,pages;
 int expected[8];
 initial begin
   for(int mode=0;mode<2;mode++)begin
     irem=mode;reset=1;step();reset=0;
     check_bank(0,0);check_bank(1,mode);check_bank(2,mode?14:0);check_bank(3,15);
     write_reg('h8000,'hfa);
     write_reg(mode?'ha000:'h8ffe,7);
     write_reg(mode?'hc000:'h9000,8);
     write_reg('h8001,2);write_reg(mode?'h8004:'h9001,3);
     check_bank(0,10);check_bank(1,7);check_bank(2,8);check_bank(3,15);
     for(int m=0;m<(mode?2:4);m++)begin
       write_reg(mode?'h9001:'hfffe,mode?((1-m)<<7):m);
       for(int n=0;n<4;n++)begin
         ppu='h2000+1024*n;#1;
         if(nt_page!==(m==0?n[1]:m==1?n[0]:m[0]))$fatal(1,"CIRAM %d %d",m,n);
       end
     end
     for(int i=0;i<8;i++)expected[i]=0;
     for(int v=0;v<128;v++)for(int i=0;i<8;i++)begin
       ppu=i*1024+19;lookahead=i*1024+734;
       cpu=irem ? 'hb000+i : 'ha03c+(i/2)*4096+(i%2)*2;
       data=irem ? 128+v : 240+(v&15);preview_write=1;#1;
       if(chr!==(1024*expected[i]+19))$fatal(1,"early CHR");
       expected[i]=irem ? v : (expected[i]&112)+(v&15);
       if(predicted_chr!==(1024*expected[i]+734))$fatal(1,"low preview");
       preview_write=0;write_reg(cpu,data);
       if(!irem)begin
         cpu++;data=248+(v>>4);preview_write=1;#1;
         if(predicted_chr!==(1024*v+734))$fatal(1,"high preview");
         preview_write=0;write_reg(cpu,data);expected[i]=v;
       end
       if(chr!==(1024*v+19))$fatal(1,"CHR %d %d",i,v);
     end
     for(int i=0;i<8;i++)begin
       if(irem)write_reg('hb000+i,17*i);
       else begin
         write_reg('ha000+(i/2)*4096+(i%2)*2,i);
         write_reg('ha001+(i/2)*4096+(i%2)*2,i);
       end
     end
     if(irem)begin
       write_reg('hb008,9);write_reg('h9005,0);write_reg('h9006,2);
       write_reg('h9004,1);write_reg('h9003,128);
       step();step();tick();
       if(irq || dut.counter!==1)$fatal(1,"H3001 stopped cycles");
       tick();if(!irq || dut.enabled)$fatal(1,"H3001 one-shot");
       tick();if(!irq || dut.counter!==0)$fatal(1,"H3001 hold");
     end else begin
       for(int s=0;s<4;s++)begin
         int mask,initial_count;
         mask=65535>>(4*s);
         initial_count=('hfedc & ~mask)+2;
         write_reg('hf001,0);
         for(int i=0;i<4;i++)write_reg('he000+i,initial_count>>(4*i));
         write_reg('hf000,0);write_reg('hf001,(2<<s)-1);
         step();step();tick();
         if(irq || dut.counter!==initial_count-1)$fatal(1,"JF early IRQ %d",s);
         tick();
         if(!irq || !dut.enabled || dut.counter!==initial_count-2)$fatal(1,"JF mask %d",s);
         tick();
         if(!irq || dut.counter!==((initial_count & ~mask)|mask))$fatal(1,"JF wrap %d",s);
       end
     end
     save_words(saved,pages);
     if(saved!==dut.control || pages!==64'h7766554433221100)$fatal(1,"save %h %h",saved,pages);
     load_words(saved,pages);
     if(!irq || saved!==dut.control)$fatal(1,"restore IRQ");
     for(int i=0;i<8;i++)begin
       ppu=i*1024;#1;
       if(chr!==(1024*17*i))$fatal(1,"restored CHR %d",i);
     end
     write_reg(irem?'h9003:'hf001,0);
     if(irq || dut.enabled)$fatal(1,"IRQ ack");
   end
   $display("PASS JH 2048 CHR page writes and previews, PRG, CIRAM, IRQ masks, one shot and state");
   $finish;
 end
endmodule
