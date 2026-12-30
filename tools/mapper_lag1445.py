# SPDX-License-Identifier: MIT
"""Exercise A4 decode, IRQ, WRAM protection, pattern prediction and saved words."""
from loader_cart1102 import run
from prepare_lag1445 import OUT
TB="""module checks;
 bit clk,reset,ce,wr,restore,wren;
 bit [15:0] a;
 bit [7:0] data;
 bit [13:0] ppu,hint;
 bit [12:0] lane;
 bit [9:0] idx;
 bit [63:0] din;
 wire [63:0] q;
 wire [24:0] prg;
 wire [21:0] chr,preview;
 wire irq,allow,a10;
 cart_top dut(.clk(clk),.ce(ce),.reset(reset),.prg_ain(a),.prg_aout(prg),
 .prg_write(wr),.prg_din(data),.prg_allow(allow),.chr_ain_orig(ppu),.chr_aout(chr),
 .game148_hint_logic(hint),.game148_hint_physical(preview),.game158_preview_write(wr),
 .irq(irq),.vram_a10(a10),.SaveStateBus_load(restore),.SaveStateBus_Adr(idx),
 .SaveStateBus_wren(wren),.SaveStateBus_Din(din),.SaveStateBus_Dout(q),
 .Savestate_MAPRAMAddr(lane),.Savestate_MAPRAMactive(restore),.Savestate_MAPRAMWrEn(1'b0));
 task step;#5;clk=1;#5;clk=0;endtask
 task store(input int address,input int val);
  wr=1;a=address;data=val;step();wr=0;
 endtask
 reg [63:0] image[0:1];
 initial begin
  reset=1;step();reset=0;ce=1;
  a='h6123;#1;if(allow!==0)$fatal(1,"RAM enabled on reset");
  store('he000,'h81);a='h6123;#1;if(allow!==1||prg!=='h3c0123)$fatal(1,"RAM");
  for(int i=0;i<64;i++)begin
   store('h8000,i);store('h8010,i^17);store('h9000,i^5);
   for(int j=0;j<4;j++)begin
    a='h8000+j*8192+'h345;#1;
    if(prg!==8192*(j==0?i:j==1?(i^17):j==2?(i^5):63)+'h345)$fatal(1,"bank");
   end
  end
  for(int i=0;i<8;i++)begin
   a='ha000+(i>>1)*4096+(i&1)*16;wr=1;data=i^5;hint=i*1024+'h133;#1;
   if(preview!=='h200133+(i^5)*1024)$fatal(1,"prediction");
   step();wr=0;
  end
  for(int i=0;i<8192;i++)begin
   ppu=i;#1;if(chr!=='h200000+(i^5120))$fatal(1,"CHR");
  end
  store('he010,'hfe);store('hf000,3);
  repeat(113)step();if(irq!==0)$fatal(1,"premature");
  step();if(dut.counter!==255)$fatal(1,"counter");
  ce=0;
  for(int j=0;j<2;j++)for(int i=0;i<8;i++)begin
   idx=32+j;lane=i;#1;image[j][8*i+:8]=q;
  end
  reset=1;step();reset=0;restore=1;wren=1;
  for(int j=0;j<2;j++)begin idx=32+j;din=image[j];step();end
  restore=0;wren=0;ce=1;
  repeat(113)step();if(irq!==0)$fatal(1,"premature restored");
  step();if(irq!==1)$fatal(1,"IRQ restored");
  store('hf010,0);if(irq!==0)$fatal(1,"ack");
  store('hf000,7);step();if(irq!==0)$fatal(1,"cycle");
  step();if(irq!==1)$fatal(1,"cycle 2");
  $display("PASS VRC7a PRG banks, 8192 CHR addresses, 8 previews, WRAM gate and IRQ checkpoint");
  $finish;
 end
endmodule
"""
if __name__=='__main__':
    import sys
    from prepare_lag1445 import simulation
    print(run('mapper',simulation() if 'fm' in sys.argv else OUT/'env','checks',TB,'cart_nrom',OUT=OUT)[-300:])
