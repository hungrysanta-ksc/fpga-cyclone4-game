module fme1103_tb;
 bit clk,reset=1,paused,wr,load,we;
 bit [15:0] addr;
 bit [7:0] data;
 bit [13:0] ppu;
 bit [9:0] wordaddr;
 bit [12:0] lane;
 bit [63:0] wordin;
 wire [63:0] result;
 wire [24:0] phys;
 wire [21:0] pattern,hint;
 wire irq,ok,a10;
 cart_top dut(.clk(clk),.reset(reset),.ce(1'b1),.paused(paused),.prg_ain(addr),.prg_din(data),
  .prg_write(wr),.prg_allow(ok),.prg_aout(phys),.chr_ain_orig(ppu),.chr_aout(pattern),
  .game158_preview_write(wr),.game148_hint_logic(ppu),.game148_hint_physical(hint),
  .irq(irq),.vram_a10(a10),.SaveStateBus_load(load),.SaveStateBus_Adr(wordaddr),
  .SaveStateBus_wren(we),.SaveStateBus_rst(1'b0),.SaveStateBus_Din(wordin),
  .Savestate_MAPRAMAddr(lane),.SaveStateBus_Dout(result));
 task tick; #5;clk=1;#5;clk=0;endtask
 task cmd(input int n,d);
  wr=1;addr='h8000;data=n;tick();addr='ha000;data=d;
  #1;if(n<8 && hint!==('h200000+d*1024))$fatal(1,"preview");
  tick();wr=0;
 endtask
 task checkaddr(input int a,b);
  addr=a;#1;if(!ok||phys!==b)$fatal(1,"PRG %h %h",a,phys);
 endtask
 initial begin
  tick();reset=0;
  for(int i=0;i<8;i++)begin ppu=i*1024;cmd(i,255-i);end
  for(int i=0;i<8;i++)begin
   ppu=i*1024+100;#1;if(pattern!==('h200000+(255-i)*1024+100))$fatal(1,"pattern");
  end
  cmd(8,21);checkaddr('h6123,'ha123);
  cmd(8,'h40);addr='h6000;#1;if(ok)$fatal;
  cmd(8,'hc0);checkaddr('h7123,'h3c1123);
  for(int i=0;i<3;i++)begin cmd(9+i,20+i);checkaddr('h8000+i*8192,(4+i)*8192);end
  checkaddr('hffff,'h1ffff);
  for(int i=0;i<4;i++)begin
   cmd(12,i);
   for(int k=0;k<4;k++)begin
    ppu='h2000+k*1024;#1;if(a10!==(i<2?k[i]:i[0]))$fatal(1,"mirror");
   end
  end
  cmd(14,1);cmd(15,0);cmd(13,129);tick();if(irq)$fatal;
  paused=1;tick();if(irq)$fatal;
  paused=0;tick();if(!irq)$fatal;
  paused=1;wordaddr=33;wordin=0;
  for(int i=0;i<8;i++)begin lane=i;#1;wordin[8*i+:8]=result[7:0];end
  if(wordin[44:42]!=7 || wordin[41:26]!='hffff)$fatal;
  reset=1;tick();if(irq)$fatal;
  reset=0;load=1;we=1;tick();if(!irq)$fatal;
  load=0;we=0;paused=0;cmd(13,0);if(irq)$fatal;
  $display("PASS FME-7 banks, preview, RAM, mirrors, underflow, pause, reset and reload");
  $finish;
 end
endmodule
