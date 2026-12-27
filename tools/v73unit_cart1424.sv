// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module v73unit_cart1424;
 bit clk, ce, paused, wr, loading;
 bit reset=1;
 bit [15:0] cpu;
 bit [13:0] ppu;
 bit [7:0] data;
 bit [12:0] lane;
 bit [9:0] regno=32;
 bit [63:0] restore;
 wire [63:0] saved;
 wire [24:0] prg;
 wire [21:0] chr;
 wire irq,allow,a10,conflict;
 cart_top dut(.clk(clk),.ce(ce),.paused(paused),.reset(reset),.prg_ain(cpu),
  .prg_din(data),.prg_write(wr),.prg_aout(prg),.prg_allow(allow),.prg_conflict(conflict),
  .chr_ain_orig(ppu),.chr_aout(chr),.vram_a10(a10),.irq(irq),
  .SaveStateBus_Din(restore),.SaveStateBus_Dout(saved),.SaveStateBus_Adr(regno),
  .SaveStateBus_load(loading),.SaveStateBus_wren(loading),.Savestate_MAPRAMAddr(lane));
 task tick;
  #3;clk=1;#3;clk=0;#1;
 endtask
 task put(input int addr, val);
  cpu=addr;data=val;wr=1;tick();wr=0;
 endtask
 task program_timer(input int val);
  for(int i=0;i<4;i++)put('h8fff+i*4096, 'hf0|(val>>(4*i)));
 endtask
 task read_image(output bit [63:0] word_out);
  for(int i=0;i<8;i++)begin
   lane=i;#1;
   if($isunknown(saved) || |saved[63:8])$fatal(1,"state encoding");
   word_out[i*8+:8]=saved[7:0];
  end
 endtask
 bit [63:0] snapshot;
 initial begin
  tick(); reset=0;ce=1;
  for(int k=0;k<256;k++)begin
   put('hf000+k,k);
   cpu='h8234;#1;
   if(!allow || conflict || prg!==((k&7)*16384+'h234))$fatal(1,"switch %d",k);
   cpu='hffff;#1;if(!allow || prg!=='h1ffff)$fatal(1,"fixed bank");
   cpu='h6000+k*32;wr=1;#1;
   if(!allow || prg!==('h3c0000+k*32))$fatal(1,"WRAM");
   wr=0;ppu=k*32;#1;if(chr!==('h200000+k*32))$fatal(1,"CHR RAM");
   ppu='h2000+k*16;#1;if(a10!==ppu[10])$fatal(1,"vertical");
  end
  program_timer('hfffc);
  put('hc000,3);
  repeat(3)begin tick();if(irq!==0)$fatal(1,"early IRQ");end
  tick();if(irq!==1)$fatal(1,"missing IRQ");
  read_image(snapshot);
  if(snapshot!=={25'b0,4'b1011,3'd7,16'hfffc,16'hfffc})$fatal(1,"IRQ save %h",snapshot);
  put('hd012,0);
  repeat(2)begin tick();if(irq!==0)$fatal(1,"ACK");end
  tick();if(irq!==1)$fatal(1,"repeat");
  reset=1;tick();reset=0;
  restore=snapshot;loading=1;tick();loading=0;
  if(irq!==1 || dut.image!==snapshot[39:0])$fatal(1,"IRQ restore");
  put('hc000,0);
  program_timer('h41fe);put('hc000,6);
  paused=1;repeat(300)tick();paused=0;
  ce=0;repeat(300)tick();ce=1;
  tick();if(irq!==0 || dut.counter!==16'h41ff)$fatal(1,"pause");
  tick();if(irq!==1 || dut.counter!==16'h41fe)$fatal(1,"8 bit overflow");
  put('hdfff,1);repeat(300)tick();
  if(irq!==0 || dut.counter!==16'h41ff)$fatal(1,"disable on ACK");
  program_timer('h9f00);put('hc000,2);
  repeat('h60ff)begin tick();if(irq!==0)$fatal(1,"split early");end
  tick();if(irq!==1 || dut.counter!==16'h9f00)$fatal(1,"split");
  $display("PASS VRC3 256 banks/WRAM/CHR, IRQ 8/16, pause, pending save/restore, 24832-cycle split");
  $finish;
 end
endmodule
