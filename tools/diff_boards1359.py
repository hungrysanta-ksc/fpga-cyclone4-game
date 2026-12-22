# SPDX-License-Identifier: MIT
"""Compare live and restored MMC5 register behavior with both released source trees."""
from prepare_boards1359 import TREE,E,M
import loader_cart1102 as spi


def compare(root,name):
    wide=name=='ex5w'
    old=E if wide else M
    ref='\n'.join((old/file).read_text() for file in ('nes_exrom_voyage1073.sv','cart_nrom.sv'))
    for symbol in ('nes_exrom_voyage1073','nes_exrom1056','cart_top'):
        ref=ref.replace(symbol,'ref_'+symbol)
    tb=ref+"""
module compare_cart;
 bit clk,reset=1,wr,store,ram,restore,small_prg;
 bit [15:0] addr;
 bit [7:0] data;
 bit [13:0] ppu;
 bit [12:0] lane;
 bit [9:0] wordaddr;
 bit [63:0] wordin;
 wire [24:0] prg[0:1];
 wire [21:0] chr[0:1],hint[0:1];
 wire [7:0] q[0:1],mem[0:1],din[0:1];
 wire [63:0] result[0:1];
 wire ok[0:1],page[0:1],vram[0:1],override_q[0:1],drive[0:1],irq[0:1];
"""
    for i,cart in enumerate(('ref_cart_top','cart_top')):
        masks=(".prg_mask(21'hfffff),.chr_mask(20'hfffff)," if wide else
               ".prg_mask(small_prg ? 21'h3ffff : 21'h7ffff),.chr_mask(small_prg ? 20'h1ffff : 20'h7ffff),")
        tb+=f"""
 {cart} unit{i}({masks}
  .clk(clk),.ce(!ram && !restore),.cpu_ce(!ram && !restore),.reset(reset),.paused(restore || ram),
  .prg_ain(addr),.prg_din(data),.prg_write(wr && !ram),.prg_read(!wr),.prg_allow(ok[{i}]),.prg_aout(prg[{i}]),
  .prg_bus_write(drive[{i}]),.prg_dout(din[{i}]),.irq(irq[{i}]),
  .chr_ain_orig(ppu),.chr_aout(chr[{i}]),.vram_a10(page[{i}]),.vram_ce(vram[{i}]),
  .chr_write(store),.chr_read(!store),.chr_din(data),.has_chr_dout(override_q[{i}]),.chr_dout(q[{i}]),
  .ppu_fetch(1'b1),.sprite_window(addr[0]),.tall_sprites(addr[1]),
  .restore_bank(restore),.Savestate_MAPRAMactive(ram),.Savestate_MAPRAMWrEn(ram && wr),
  .Savestate_MAPRAMAddr(lane),.Savestate_MAPRAMWriteData(data),.Savestate_MAPRAMReadData(mem[{i}]),
  .game158_preview_write(1'b0),.game148_hint_logic(ppu),.game148_hint_physical(hint[{i}]),
  .SaveStateBus_load(restore),.SaveStateBus_wren(restore),
  .SaveStateBus_rst(1'b0),.SaveStateBus_Adr(wordaddr),.SaveStateBus_Dout(result[{i}]),.SaveStateBus_Din(wordin));
"""
    tb+="""
 int samples=0;
 task check;
  #1;
  if(!reset)begin
   if({prg[0],chr[0],hint[0],irq[0],page[0],vram[0],ok[0],drive[0],override_q[0],result[0]}!==
      {prg[1],chr[1],hint[1],irq[1],page[1],vram[1],ok[1],drive[1],override_q[1],result[1]} ||
      (drive[0] && din[0]!==din[1]) || (ram && mem[0]!==mem[1]) || (override_q[0] && q[0]!==q[1]))
      $fatal(1,"MMC5 mismatch sample=%d cpu=%h ppu=%h",samples,addr,ppu);
   samples++;
  end
 endtask
 task tick;check();clk=1;check();clk=0;endtask
 initial begin
  for(int m=0;m<2;m++)begin
   small_prg=m;reset=1;tick();tick();reset=0;
   ram=1;wr=1;
   for(int i=0;i<1024;i++)begin lane=i;data=i^(i>>6);tick();end
   wr=0;
   for(int i=0;i<1024;i++)begin lane=i;tick();end
   ram=0;
   for(int i=0;i<32768;i++)begin
    addr=i%4==0 ? 'h5100+((i>>2)%64) : i%4==1 ? 'h5c00+((i>>2)%1024) : $urandom;
    ppu=i;wr=i%4<2;store=i[6];data=$urandom;
    lane=i%8;wordaddr=32+i%4;wordin={$urandom,$urandom};restore=i%137<8;
    tick();
   end
   restore=0;wr=0;store=0;
  end
  $display("PASS MMC5 old/new cart outputs %d",samples);$finish;
 end
endmodule"""
    spi.run('diff-'+name,root/TREE,'compare_cart',tb,'nes_exrom_voyage1073 cart_nrom',OUT=root)
