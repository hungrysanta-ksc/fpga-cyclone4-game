module ex5s_tb;
 bit clk,reset=1,wr,store;
 bit [15:0] addr;
 bit [7:0] data;
 bit [13:0] ppu;
 wire [24:0] prg;
 wire [21:0] chr;
 wire [7:0] q;
 bit restore,ram;
 bit [12:0] lane;
 wire [63:0] word_out;
 wire [7:0] saved_ram;
 wire ok,a10,vram,override_q;
 cart_top dut(.clk(clk),.ce(!ram && !restore),.cpu_ce(!ram && !restore),.reset(reset),.paused(restore || ram),
  .prg_ain(addr),.prg_din(data),.prg_write(wr && !ram),.prg_read(!wr),.prg_allow(ok),.prg_aout(prg),
  .chr_ain_orig(ppu),.chr_aout(chr),.vram_a10(a10),.vram_ce(vram),
  .chr_write(store),.chr_din(data),.has_chr_dout(override_q),.chr_dout(q),
  .ppu_fetch(1'b1),.sprite_window(1'b0),.tall_sprites(1'b1),
  .restore_bank(restore),.Savestate_MAPRAMactive(ram),.Savestate_MAPRAMWrEn(ram && wr),
  .Savestate_MAPRAMAddr(lane),.Savestate_MAPRAMWriteData(data),.Savestate_MAPRAMReadData(saved_ram),
  .game158_preview_write(1'b0),.game148_hint_logic(ppu),
  .SaveStateBus_load(1'b0),.SaveStateBus_wren(1'b0),
  .SaveStateBus_rst(1'b0),.SaveStateBus_Adr(10'd32),.SaveStateBus_Dout(word_out),.SaveStateBus_Din(64'd0));
 task tick;#5;clk=1;#5;clk=0;endtask
 task write_reg(input int a,d);
  addr=a;wr=1;data=d;tick();wr=0;tick();
 endtask
 task check_nt(input int a,d);
  ppu=a;tick();if({vram,override_q,q}!=={2'b01,d[7:0]})$fatal(1,"nametable %h %h",a,q);
 endtask
 initial begin
  tick();tick();reset=0;tick();
  addr='hffff;#1;if(!ok || prg!=='h3ffff)$fatal(1,"reset bank");
  addr='h6000;#1;if(ok)$fatal(1,"RAM exposed");
  write_reg('h5105,'he4);
  write_reg('h5106,'h3e);
  write_reg('h5107,2);
  for(int k=0;k<1024;k++)begin
    ppu='h2800+k;data=(k>>2)^k;store=1;tick();
  end
  store=0;
  for(int k=0;k<1024;k++)check_nt('h2800+k,(k>>2)^k);
  check_nt('h2c00,'h3e);check_nt('h2fbf,'h3e);check_nt('h2fc0,'haa);check_nt('h2fff,'haa);
  write_reg('h5104,2);check_nt('h2801,0);
  write_reg('h5104,0);check_nt('h2801,1);
  ram=1;lane=1;tick();if(saved_ram!==1)$fatal(1,"ExRAM save");
  data='hbe;wr=1;store=1;tick();wr=0;store=0;ram=0;
  check_nt('h2801,'hbe);
  lane=6;#1;if(word_out!==64'h3e)$fatal(1,"fill save");
  restore=1;data='h53;tick();lane=7;data=1;tick();restore=0;
  check_nt('h2c00,'h53);check_nt('h2fff,'h55);
  write_reg('h5105,'h44);
  for(int k=0;k<4;k++)begin
   ppu='h2000+(k<<10);tick();
   if(!vram || override_q || a10!==k[0])$fatal(1,"CIRAM page %d",k);
  end
  $display("PASS MMC5 ExRAM 1024 cells, fill, CIRAM, reset vector and no WRAM");
  $finish;
 end
endmodule
