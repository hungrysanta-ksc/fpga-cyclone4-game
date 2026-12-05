module cart1118_tb;
 localparam bit SHORT=@SHORT@;
 bit clk,reset=1,wr,preview,restore;
 bit [15:0] addr;
 bit [7:0] data;
 bit [13:0] ppu;
 bit [9:0] regnum;
 bit [2:0] lane;
 bit [63:0] state_in;
 wire [63:0] state_out;
 wire [24:0] prg;
 wire [21:0] chr,hint;
 wire [7:0] dout;
 wire ok,drive,a10,irq;
 cart_top dut(.clk(clk),.ce(1'b1),.cpu_ce(1'b1),.reset(reset),.paused(1'b0),
  .prg_ain(addr),.prg_din(data),.prg_write(wr),.prg_read(!wr),.prg_allow(ok),.prg_aout(prg),
  .prg_from_ram(8'hac),.prg_dout(dout),.prg_bus_write(drive),
  .chr_ain_orig(ppu),.chr_aout(chr),.vram_a10(a10),.irq(irq),
  .game158_preview_write(preview),.game148_hint_logic(ppu),
  .game148_hint_physical(hint),.SaveStateBus_load(restore),.SaveStateBus_wren(restore),
  .SaveStateBus_rst(1'b0),.SaveStateBus_Adr(regnum),.SaveStateBus_Din(state_in),
  .Savestate_MAPRAMAddr({10'd0,lane}),.SaveStateBus_Dout(state_out));
 task tick;#5;clk=1;#5;clk=0;endtask
 task put(input int a,d);
  addr=a;wr=1;data=d;tick();wr=0;#1;
 endtask
 task reload(input int n,input logic [63:0] value);
  regnum=n;state_in=value;restore=1;tick();restore=0;
 endtask
 task preview_bank(input int a,d,expected);
  addr=a;data=d;preview=1;wr=1;#2;
  if(hint!=='h200000+((expected>>SHORT)<<10)+93)$fatal(1,"pending CHR %h %h",a,hint);
  tick();wr=0;preview=0;#2;
  if(chr!==hint || chr!=='h200000+((expected>>SHORT)<<10)+93)$fatal(1,"CHR bank %h",chr);
 endtask
 logic [63:0] saved_ctrl;
 task capture_control;
  regnum=32;
  for(int i=0;i<8;i++)begin
   lane=i;#1;saved_ctrl[8*i+:8]=state_out[7:0];
  end
 endtask
 int a,bank0,bank1;
 initial begin
  tick();reset=0;tick();
  addr='hffff;#1;if(prg!==(SHORT?'h1ffff:'h3ffff))$fatal(1,"fixed last bank");
  for(int i=0;i<32;i++)begin
   put('h8fff,i);put('hafff,31-i);
   bank0=i&(SHORT?15:31);bank1=(31-i)&(SHORT?15:31);
   addr='h8000;#1;if(prg!==(bank0<<13))$fatal(1,"PRG 0");
   addr='ha000;#1;if(prg!==(bank1<<13))$fatal(1,"PRG 1");
  end
  for(int r=0;r<8;r++)begin
   ppu=(r<<10)+93;
   a='hb000+((r>>1)<<12)+(r&1)*(SHORT?1:4);
   put(a+(SHORT?2:8),0);
   for(int v=0;v<256;v++)begin
    preview_bank(a,v,v==0?0:(((v-1)&240)|(v&15)));
    preview_bank(a+(SHORT?2:8),v>>4,v);
   end
  end
  reload(33,64'hff80402110080402);
  regnum=33;
  for(int i=0;i<8;i++)begin
   lane=i;ppu=i<<10;#2;
   if(state_out[7:0]!==state_in[8*i+:8] || chr!=='h200000+((state_in[8*i+:8]>>SHORT)<<10))
    $fatal(1,"state lane %d",i);
  end
  for(int m=0;m<4;m++)begin
   put('h9000,m);
   for(int q=0;q<4;q++)begin
    ppu='h2000+1024*q;#1;
    if(a10!==(!SHORT && m[1]?m[0]:(m[0]?q[1]:q[0])))$fatal(1,"nametable");
   end
  end
  if(SHORT)begin
   put('h6000,1);addr='h6fff;#1;if(ok || !drive || dout!==8'had)$fatal(1,"latch");
   put('h7000,0);if(ok || drive)$fatal(1,"latch range");
   addr='h6000;#1;if(dout!==8'had)$fatal(1,"unexpected latch write");
   reload(34,0);if(dout!==8'hac)$fatal(1,"latch restore");
   put('hf002,7);repeat(300)tick();if(irq)$fatal(1,"VRC2 IRQ");
  end else begin
   put('h9004,2);addr='h8000;#1;if(prg!=='h3c000)$fatal(1,"swap");
   addr='hc000;#1;if(prg!=='h3e000)$fatal(1,"swap bank0");
   put('hf000,14);put('hf008,15);put('hf004,6);
   tick();if(irq)$fatal(1,"early CPU IRQ");
   tick();if(!irq)$fatal(1,"missing CPU IRQ");
   put('hf00c,0);if(irq)$fatal(1,"ack");
   put('hf004,3);repeat(100)tick();
   capture_control();
   put('hf004,0);repeat(300)tick();
   if(irq)$fatal(1,"disabled IRQ");
   reload(32,saved_ctrl);
   repeat(127)tick();if(irq)$fatal(1,"early line IRQ");
   tick();if(!irq)$fatal(1,"missing line IRQ");
   capture_control();
   put('hf00c,0);if(irq)$fatal(1,"line ack");
   reload(32,saved_ctrl);if(!irq)$fatal(1,"pending IRQ restore");
   put('hf00c,0);if(irq)$fatal(1,"restored IRQ ack");
   repeat(228)tick();if(!irq)$fatal(1,"reenable");
  end
  $display("PASS VRC short=%d PRG, 2048 CHR banks, preview, restore, mirror, latch/IRQ",SHORT);
  $finish;
 end
endmodule
