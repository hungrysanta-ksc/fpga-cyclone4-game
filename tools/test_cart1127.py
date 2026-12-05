"""CNROM register, SPI and post-start gameplay regression."""
from prepare_cart1127 import *
from test_cart1102 import seed
from test_cart1105 import test
from test_cart1115 import display
import loader_cart1102 as spi
import sys

def scene(key):
    state=seed(key,OUT=OUT)
    # NMI handler has already taken the active-low edge.
    state[2*8+4]&=~8
    return state

def loader_tb(tb):
    tb=tb.replace('wire short_prg;','wire [4:0] cfg;')
    tb=tb.replace('endpoint(.mem_clk','endpoint(.nr_config(cfg),.mem_clk').replace(
        'boot(.clk','boot(.bank_mask(cfg[4:3]),.short_prg(cfg[1]),.clk')
    tb=tb.replace('half<=0','half<=31').replace('prg=32768;n=65536;',"""
   if(half[4:3]==2) begin
    restart();packet('h60,0,2+4*half);
    if(!spi_failed || loaded || running)$fatal(1,"bank mask");
    continue;
   end
   prg=half[0]?16384:32768;n=prg+8192*(1+int'(half[4:3]));""")
    tb=tb.replace('address<32768','address<(cfg[1]?16384:32768)').replace('addr+=n-prg','addr+=8192')
    tb=tb.replace('   edge_write(0);',"""   if(cfg!=={half[4:2],half[0],half[1]})$fatal(1,"configuration");
   edge_write(0);""").replace('   edge_write(n-1);',"""
   for(int k=prg+8192;k<n;k+=8192)begin edge_write(k-1);edge_write(k);end
   edge_write(n-1);""")
    return tb

def registers():
    b=OUT/'m3'
    bus=next(line for line in (b/'rtl/nes.v').read_text().splitlines() if line.startswith('assign prg_din ='))
    tb=(spi.TESTS/'cart1104_tb.sv').read_text().split(' initial begin')[0]
    tb=tb.replace("load(1'b0)","load(load)").replace("wren(1'b0)","wren(load)").replace("10'd0","10'd32").replace("64'd0","saved")
    tb=tb.replace('.prg_din(data)','.prg_din(prg_din)').replace(' cart_top dut(', """ bit load;
 bit [63:0] saved;
 wire [63:0] q;
 bit [12:0] lane;
 bit [4:0] cfg;
 wire prg_conflict,prg_conflict_d0;
 wire [7:0] dbus=data;
 wire [7:0] prg_din;
 bit [7:0] cpumem_din;
 """+bus+"""
 cart_top dut(.flags({45'd0,cfg,14'd0}),.SaveStateBus_Dout(q),.Savestate_MAPRAMAddr(lane),
 .prg_conflict(prg_conflict),.prg_conflict_d0(prg_conflict_d0),""")
    tb+="""
 initial begin
  for(int m=0;m<32;m++)begin
   if(m[4:3]==2)continue;
   cfg=m; reset=1;tick();reset=0;tick();if(q!==0)$fatal;
   for(int i=0;i<32768;i++)begin
    addr='h8000+i;#1;
    if(!ok || prg!==(cfg[1]?i%16384:i) || prg_conflict!==!cfg[2])$fatal(1,"PRG");
   end
   for(int i=0;i<4;i++)begin
    for(int j=0;j<4;j++)begin
     int value;
     value=i&(cfg[2]?3:j)&cfg[4:3];
     addr='h8000+j;cpumem_din=j;data=i;preview=1;ppu='h123;#1;
     if(hint!==('h200123+8192*value))$fatal(1,"hint");
     write_reg('h8000+j,i);preview=0;#1;if(q!==value)$fatal(1,"latch");
    end
    for(int k=1;k<8;k++)begin lane=k;#1;if(q!==0)$fatal;end
    lane=0;#1;saved=q;
    write_reg('hffff,3-i);wr=1;load=1;tick();wr=0;load=0;#1;
    if(q!==(i&cfg[4:3]))$fatal(1,"load");
    write_reg('h7fff,0);if(q!==saved || ok || prg_conflict)$fatal;
    for(int k=0;k<8192;k++)begin
     ppu=k;#1;
     if(ca || chr!==('h200000+(i&cfg[4:3])*8192+k) || hint!==chr)$fatal(1,"CHR");
    end
   end
   for(int i=8192;i<12288;i++)begin
    ppu=i;#1;if(a10!==(cfg[0]?ppu[10]:ppu[11]) || chr!==('h3a0000+1024*a10+i%1024))$fatal(1,"CIRAM");
   end
  end
  $display("PASS CNROM 24 configurations, direct and AND, PRG, CHR, H/V, save and restore");$finish;
 end
endmodule"""
    spi.run('registers-m3',b,'cart1104_tb',tb,'cart_nrom',OUT=OUT)

def exercise(kind):
    if kind in GAMES:
        test(kind,scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES)
        display(kind,OUT=OUT,GAMES=GAMES,edition=1127)
    elif kind=='loader':spi.loader('m3',OUT=OUT,CARTS=CARTS,adapt=loader_tb)
    elif kind=='registers':registers()
    else:raise ValueError(kind)

if __name__=='__main__':
    for kind in sys.argv[1:] or [*GAMES,'registers','loader']:exercise(kind)
