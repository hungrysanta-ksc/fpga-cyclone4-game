module cart1105_tb;
 bit clk,reset=1,wr,preview;
 bit [15:0] addr;
 bit [7:0] data;
 bit [13:0] ppu;
 wire [24:0] prg;
 wire [21:0] chr,hint;
 wire ok,a10,ca;
 cart_top dut(.clk(clk),.ce(1'b1),.cpu_ce(1'b1),.reset(reset),.paused(1'b0),
  .prg_ain(addr),.prg_din(data),.prg_write(wr),.prg_read(!wr),.prg_allow(ok),.prg_aout(prg),
  .chr_ain_orig(ppu),.chr_aout(chr),.chr_allow(ca),.vram_a10(a10),
  .game158_preview_write(preview),.game148_hint_logic(ppu),
  .game148_hint_physical(hint),.SaveStateBus_load(1'b0),.SaveStateBus_wren(1'b0),
  .SaveStateBus_rst(1'b0),.SaveStateBus_Adr(10'd0),.SaveStateBus_Din(64'd0));
 task tick;#5;clk=1;#5;clk=0;endtask
 task write_reg(input int a,d);
  addr=a;wr=1;data=d;tick();wr=0;tick();
 endtask
 initial begin
  tick();tick();reset=0;tick();
  addr='hffff;#2;if(prg!==((1<<@P@)-1))$fatal(1,"PRG mask");
  for(int mode=0;mode<2;mode++)begin
   write_reg('h8000,2+128*mode);
   for(int i=0;i<256;i++)begin
    write_reg('h8001,i);
    ppu=(mode?0:4096)+323;#2;
    if(chr!==('h200000+((1024*i+323)&((1<<@C@)-1))) || hint!==chr)
     $fatal(1,"CHR mode %d register %d actual %h hint %h",mode,i,chr,hint);
   end
  end
   ppu='h2800;#2;if(a10!==1)$fatal(1,"horizontal reset");
   write_reg('ha000,0);#1;if(a10!==0)$fatal(1,"vertical switch");
   write_reg('ha001,'h80);
   for(int k=0;k<8192;k++)begin
    addr='h6000+k;wr=1;#1;if(!ok || prg!==('h3c0000+k))$fatal(1,"RAM %h",prg);
   end
   wr=0;write_reg('ha001,'hc0);addr='h6200;wr=1;#1;if(ok)$fatal(1,"write protect");
   wr=0;#1;if(!ok)$fatal(1,"read protect");
   $display("PASS MMC3 PRG mask, 512 CHR bank/preview pairs, reset mirror, switch, 8192 RAM addresses, write protect");
  $finish;
 end
endmodule
