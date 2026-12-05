module taito1133_tb;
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
 bit [63:0] cfg;
 bit [63:0] saved[0:1];
 cart_top dut(.cpu_ce(1'b1),.flags(cfg),.clk(clk),.reset(reset),.ce(1'b1),.paused(paused),.prg_ain(addr),.prg_din(data),
  .prg_write(wr),.prg_allow(ok),.prg_aout(phys),.chr_ain_orig(ppu),.chr_aout(pattern),
  .game158_preview_write(wr),.game148_hint_logic(ppu),.game148_hint_physical(hint),
  .irq(irq),.vram_a10(a10),.SaveStateBus_load(load),.SaveStateBus_Adr(wordaddr),
  .SaveStateBus_wren(we),.SaveStateBus_rst(1'b0),.SaveStateBus_Din(wordin),
  .Savestate_MAPRAMAddr(lane),.SaveStateBus_Dout(result));
 task tick; #5;clk=1;#5;clk=0;endtask
 task automatic put(input int a,v);
  addr=a;data=v;wr=1;tick();wr=0;
 endtask
 task automatic snapshot;
  paused=1;
  for(int i=0;i<2;i++)for(int j=0;j<8;j++)begin
   wordaddr=32+i;lane=j;#1;saved[i][j*8+:8]=result[7:0];
  end
  paused=0;
 endtask
 task automatic restore;
  load=1;we=1;
  for(int i=0;i<2;i++)begin wordaddr=32+i;wordin=saved[i];tick();end
  load=0;we=0;
 endtask
 task automatic pulse12;
  ppu=0;repeat(3)tick();ppu='h1000;tick();
 endtask
 initial begin
  for(int mode=0;mode<4;mode++)begin
   cfg=mode<<14;reset=1;tick();reset=0;ppu='h2400;#1;
   if(a10!==mode[0])$fatal(1,"initial mirror");
   for(int i=0;i<256;i++)begin
    put('h8000,i);put('h8001,255-i);
    for(int k=0;k<4;k++)begin
     addr='h8100+8192*k;#1;
     if(!ok || phys!==256+8192*(k==0?(i&15):k==1?15-(i&15):12+k))$fatal(1,"PRG %h",phys);
    end
    for(int k=0;k<8;k++)begin
     ppu=k*1024+43;wr=1;addr=k<4?'h8002+(k>>1):'ha000+k-4;data=i;#1;
     if(hint!==('h200000+1024*(k<4?((i*2+k%2)&127):(i&127))+43))$fatal(1,"hint");
     tick();wr=0;#1;if(pattern!==hint || pattern!==('h200000+1024*(k<4?((i*2+k%2)&127):(i&127))+43))
      $fatal(1,"CHR bank mode=%d i=%d k=%d addr=%h sel=%d ppu=%h pattern=%h hint=%h c0=%h c1=%h bank=%h",mode,i,k,addr,dut.sel,ppu,pattern,hint,dut.c0,dut.c1,dut.bank(ppu[12:10],dut.c0,dut.c1,dut.c2,dut.c3,dut.c4,dut.c5));
    end
   end
   addr='h6000;#1;if(ok)$fatal(1,"unexpected PRG RAM");
   ppu='h2400;put('h8000,0);put('he000,64);#1;
   if(a10===mode[1])$fatal(1,"E000 mirror decode");
   put('h8000,64);#1;if(a10)$fatal(1,"horizontal");
   addr='h8000;#1;if(phys!==0)$fatal(1,"PRG");
   put('he000,3);put('h8000,0);#1;if(!a10)$fatal(1,"vertical");
   ppu='h1000;#1;if(pattern!==(mode[1]?'h21fc00:'h200c00))$fatal(1,"E000 alias");
   put('hc000,254);put('hc001,0);put('hc002,1);
   pulse12();pulse12();repeat(7)tick();snapshot();
   if(mode[1] && saved[1][20:16]!=15)$fatal(1,"remaining delay");
   paused=1;repeat(40)tick();paused=0;
   if(irq)$fatal(1,"pause");
   reset=1;tick();reset=0;restore();
   repeat(14)begin tick();if(irq)$fatal(1,"early");end
   tick();if(irq!==mode[1])$fatal(1,"IRQ");
   put('hc003,0);if(irq)$fatal(1,"disable");
   if(!mode[1])begin
    addr='ha000;#1;if(phys!==0)$fatal(1,"C001 alias");
    ppu=0;#1;if(pattern!=='h200800)$fatal(1,"C002 alias");
   end
  end
  $display("PASS Taito 4 modes, 4096 PRG, 8192 CHR previews, aliases, IRQ delay, paused save and restore");$finish;
 end
endmodule
