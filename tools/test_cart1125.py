"""Check all four NROM wirings and round-trip a running scene."""
from prepare_cart1125 import *
from play_cart1125 import FRAME
from test_fme1103 import seed
from test_cart1105 import test
from test_cart1115 import display
import loader_cart1102 as spi
import sys

def scene(key,*,OUT=OUT):
    state=seed(key,OUT=OUT,frame_no=FRAME,work=False)
    state[2*8+4]&=~8
    return state

def exercise(kind,*,OUT=OUT,ARGS=ARGS,scene=scene,edition=1125):
    name='nr0'
    b=OUT/name
    if kind=='game':
        test('boko',scene=scene,ARGS=ARGS,**{k:ARGS[k] for k in ('OUT','CARTS','GAMES')})
    elif kind=='display':
        display('boko',OUT=OUT,GAMES=GAMES,edition=edition)
    elif kind=='loader':
        spi.loader(name,OUT=OUT,CARTS=CARTS)
    elif kind=='registers':
        tb="""module nrom_tb;
 reg [15:0] a;reg [13:0] p;reg [1:0] cfg;reg wr;
 wire [24:0] pa;wire [21:0] ca,hint;wire allow,ce,a10,irq,write_chr;
 cart_top dut(.flags({48'd0,cfg,14'd0}),.prg_ain(a),.prg_aout(pa),.prg_write(wr),
  .prg_allow(allow),.chr_ain_orig(p),.chr_aout(ca),.game148_hint_logic(p),
  .game148_hint_physical(hint),.vram_ce(ce),.vram_a10(a10),.irq(irq),.chr_allow(write_chr));
 initial begin
  for(int i=0;i<4;i++) begin
   cfg=i;
   for(int j=0;j<65536;j++)begin
    a=j;p=j;wr=0;#1;
    if(allow!==(j<8192 || j>=32768) || irq || write_chr)$fatal(1,"decode");
    if(j>=32768 && pa!==(j%(i>=2?16384:32768)))$fatal(1,"PRG");
    if(ce!==p[13] || hint!==('h200000+(j%8192)))$fatal(1,"hint");
    if(!ce && ca!==hint)$fatal(1,"CHR");
    if(ce && ca!==('h3a0000 + (((i&1)?(j>>10):(j>>11))&1)*1024+j%1024))$fatal(1,"CIRAM");
    wr=1;#1;if(j>=8192 && allow)$fatal(1,"write");
   end
  end
  $display("PASS NROM 4 modes x 65536 addresses");$finish;
 end
endmodule"""
        spi.run('registers-'+name,b,'nrom_tb',tb,'cart_nrom',OUT=OUT)
    else:raise ValueError(kind)

if __name__=='__main__':
    for part in sys.argv[1:] or ['registers','loader','game','display']:exercise(part)
