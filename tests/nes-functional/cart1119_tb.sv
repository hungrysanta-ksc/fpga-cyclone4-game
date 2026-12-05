module cart1119_tb;
 bit clk,reset=1,wr,preview;
 bit [15:0] addr;
 bit [7:0] data;
 bit [13:0] ppu;
 wire [24:0] prg;
 wire [21:0] chr,hint;
 wire ok,a10,ca,irq;
 bit load;
 bit [63:0] value;
 wire [63:0] result;
 cart_top dut(.clk(clk),.ce(1'b1),.cpu_ce(1'b1),.reset(reset),.paused(1'b0),
  .prg_ain(addr),.prg_din(data),.prg_write(wr),.prg_read(!wr),.prg_allow(ok),.prg_aout(prg),
  .chr_ain_orig(ppu),.chr_aout(chr),.chr_allow(ca),.vram_a10(a10),
  .game158_preview_write(preview),.game148_hint_logic(ppu),
  .game148_hint_physical(hint),.irq(irq),.SaveStateBus_load(load),.SaveStateBus_wren(load),
  .SaveStateBus_rst(1'b0),.SaveStateBus_Adr(10'd34),.SaveStateBus_Din(value),.Savestate_MAPRAMAddr(13'd0),.SaveStateBus_Dout(result));
 task tick;#5;clk=1;#5;clk=0;endtask
 task write_reg(input int a,d);
  addr=a;wr=1;data=d;tick();wr=0;tick();
 endtask
 // Keep the two CHR halves distinct through the real tile fetcher, including
 // the alternate low plane and a response whose only error is CHR A18.
 bit submit,reply,stop;
 bit [15:0] tag;
 bit [7:0] alt_mask,byte_in;
 bit [19:0] response;
 wire ready,req,valid,fault,done,cancel;
 wire [19:0] key;
 wire [7:0] pixel;
 wire [4:0] position;
 nes_tile205 #(.EXTERNAL_PLAN(1)) fetch(
  .clk(clk),.reset(reset),.stop(stop),.lease_valid(1'b1),.lease_generation(16'd5),
  .plan_short(1'b0),.plan_valid(submit),.plan_ready(ready),.plan_kind(2'd0),
  .plan_generation(16'd5),.plan_slot(10'd1),.plan_tag(tag),.plan_rows(48'd0),
  .plan_mask(8'hff),.plan_alt_mask(alt_mask),.plan_alt_tags({8{16'h0123}}),
  .mem_idle(1'b1),.mem_ready(1'b1),.mem_request(req),.mem_cancel(cancel),.mem_address(key),
  .mem_response(reply),.mem_error(1'b0),.response_address(response),
  .response_generation(16'd5),.from_rom(1'b0),.second_plane(8'd0),.response_data(byte_in),
  .out_valid(valid),.out_ready(1'b1),.out_data(pixel),.out_index(position),.fault(fault),.done(done));
 task start_tile(input int bank,mask);
  tag=bank;alt_mask=mask;submit=1;#1;if(!ready)$fatal(1,"tile not ready");
  tick();submit=0;
 endtask
 task check_tile(input int bank,mask);
  start_tile(bank,mask);
  for(int i=0;i<16;i++)begin
   response=((!i[0] && mask[i>>1]?'h123:bank)<<4)+(i[0]?8:0);
   if(!req || key!==response)$fatal(1,"unexpected CHR address %h %h",key,response);
   tick();byte_in={response[18],i[6:0]};reply=1;tick();reply=0;#1;
   if(!valid || pixel!==byte_in || position!==i)$fatal(1,"tile response");
   tick();
  end
  if(!done || fault)$fatal(1,"incomplete tile");
 endtask
 task pulse12;
  ppu=0;repeat(5)tick();ppu='h1000;tick();ppu=0;tick();
 endtask
 initial begin
  tick();tick();reset=0;tick();
  addr='hffff;#2;if(prg!==((1<<17)-1))$fatal(1,"PRG mask");
  for(int mode=0;mode<2;mode++)begin
   write_reg('h8000,2+128*mode);
   for(int i=0;i<256;i++)begin
    write_reg('h8001,i);
    ppu=(mode?0:4096)+323;#2;
    if(chr!==('h200000+((1024*i+323)&((1<<19)-1))) || hint!==chr)
     $fatal(1,"CHR mode %d register %d actual %h hint %h",mode,i,chr,hint);
   end
  end
   for(int ext=0;ext<4;ext++)begin
    for(int m=0;m<2;m++)begin
     write_reg('h8000,128*m);
     for(int i=0;i<8;i++)begin
      ppu=1024*i+19;
      write_reg('h4020,0);
      addr='h5fff;data=(ext&1)+((ext>>1)<<4);preview=1;wr=1;#1;
      if(hint[18]!==ext[i/4] || chr[18] || hint[17:0]!==chr[17:0])$fatal(1,"preview");
      tick();preview=0;wr=0;#1;
      if(hint!==chr || result!==ext)$fatal(1,"upper state");
      write_reg('h401f,0);write_reg('h6000,0);
      if(result!==ext)$fatal(1,"extension aliases");
      write_reg('h4132,0);value=ext;load=1;tick();load=0;#1;
      if(result!==ext || chr[18]!==ext[i/4])$fatal(1,"restore");
     end
    end
   end
   write_reg('hc000,0);write_reg('hc001,0);write_reg('he001,0);
   pulse12();if(!irq)$fatal(1,"reload IRQ");
   write_reg('he000,0);write_reg('he001,0);
   pulse12();if(irq)$fatal(1,"counter already zero");
   write_reg('hc000,1);write_reg('hc001,0);pulse12();if(irq)$fatal(1,"early IRQ");
   pulse12();if(!irq)$fatal(1,"decrement IRQ");
   ppu='h2800;#2;if(a10!==1)$fatal(1,"horizontal reset");
   write_reg('ha000,0);#1;if(a10!==0)$fatal(1,"vertical switch");
   write_reg('ha001,'h80);
   for(int k=0;k<8192;k++)begin
    addr='h6000+k;wr=1;#1;if(!ok || prg!==('h3c0000+k))$fatal(1,"RAM %h",prg);
   end
   wr=0;write_reg('ha001,'hc0);addr='h6200;wr=1;#1;if(ok)$fatal(1,"write protect");
   wr=0;#1;if(!ok)$fatal(1,"read protect");
   check_tile('h0123,0);check_tile('h4123,0);check_tile('h4123,'h55);
   start_tile('h4123,0);tick();response=key^'h40000;reply=1;tick();reply=0;#1;
   if(!fault || valid || done)$fatal(1,"aliased response");
   stop=1;tick();stop=0;start_tile('h4123,0);tick();stop=1;tick();
   if(!cancel || req || valid || done)$fatal(1,"STOP");
   stop=0;check_tile('h0123,0);
   $display("PASS MMC12 tile A18, alternate, wrong reply, STOP");
   $display("PASS MMC12 upper pages, inversion, restore, A12 rev A, PRG mask, 512 CHR bank/preview pairs, reset mirror, switch, 8192 RAM addresses, write protect");
  $finish;
 end
endmodule
