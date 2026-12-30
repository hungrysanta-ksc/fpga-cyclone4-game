// SPDX-License-Identifier: MIT
module checks;
 bit clk,ce,wr,rd,reset;
 bit [15:0] a;
 bit [7:0] v,read_data;
 wire [15:0] mm,ss;
 wire [7:0] q;
 wire irq;
 mmc5_audio1442 music(clk,ce,reset,wr,rd,a,v,read_data,16'hffff,mm,irq,,q);
 sunsoft5b1442 psg(clk,reset,ce,wr,a,v,16'hffff,ss);
 task tick;#5;clk=1;#5;clk=0;endtask
 task store(input int addr,input int val);
   wr=1;a=addr;v=val;tick();wr=0;
 endtask
 task reg5(input int addr,input int val);
   store('hc000,addr);store('he000,val);
 endtask
 integer t1,t2,t3,pa,pb;
 bit [2:0] prev;
 initial begin
   ce=1;reset=1;tick();reset=0;
   store('h5015,3);
   for(int i=0;i<2;i++)begin
     store('h5000+4*i,8'hbf);store('h5002+4*i,4+i);store('h5003+4*i,0);
   end
   a='h5015;
   if(q!==3)$fatal(1,"length");
   reg5(0,3);reg5(2,4);reg5(4,8);
   reg5(7,56);reg5(8,15);reg5(9,14);reg5(10,13);
   prev=psg.tone;
   for(int i=0;i<1536;i++)begin
     tick();t1+=psg.tone[0]^prev[0];t2+=psg.tone[1]^prev[1];t3+=psg.tone[2]^prev[2];
     prev=psg.tone;pa+=music.level[0]!=0;pb+=music.level[1]!=0;
     if($isunknown(mm)||$isunknown(ss))$fatal(1,"output");
   end
   if(t1!=32 || t2!=24 || t3!=12 || !pa || !pb)$fatal(1,"tone %d %d %d %d %d",t1,t2,t3,pa,pb);
   store('h5015,0);if(q!==0)$fatal(1,"mute");
   store('h5011,37);store('h5011,0);if(music.pcm!==37)$fatal(1,"zero hold");
   store('h5010,129);rd=1;a='h8000;read_data=63;tick();read_data=0;tick();
   if(!irq || music.pcm!==63)$fatal(1,"pcm irq");
   a='h5010;tick();if(irq)$fatal(1,"irq clear");rd=0;
   reg5(11,1);reg5(13,13);reg5(8,16);
   repeat(1024)tick();
   if(psg.level!==31 || !psg.halt || psg.lfsr==1)$fatal(1,"envelope");
   ce=0;prev=psg.tone;repeat(100)tick();if(psg.tone!==prev)$fatal(1,"pause");
   $display("PASS 5B tone/noise/envelope, MMC5 pulses/PCM/IRQ");$finish;
 end
endmodule
