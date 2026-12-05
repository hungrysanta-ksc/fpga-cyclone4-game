"""Verify UxROM using the physical PRG bus expression and SPI command path."""
from prepare_cart1129 import *
import loader_cart1102 as spi
import sys

def loader_tb(tb):
    tb=tb.replace('wire short_prg;', "wire [3:0] cfg;wire [19:0] total=20'h08000 << cfg[3:2];")
    tb=tb.replace('endpoint(.mem_clk','endpoint(.ux_config(cfg),.mem_clk').replace('boot(.clk','boot(.ux_total(total),.clk')
    tb=tb.replace('half<=0','half<=15').replace('prg=131072;n=139264;',"""
   prg=32768 << ((half>>2)^2);n=prg;
   restart();packet('h60,0,66);
   if(!spi_failed || loaded || running)$fatal(1,"invalid config accepted");""")
    tb=tb.replace('((address<131072)?address[0]:address[3])','address[0]')
    tb=tb.replace('boot.loader.loaded_bytes=addr;', 'boot.loader.loaded_bytes=addr;boot.loader.low_full=(&addr[7:0]);')
    tb=tb.replace('edge_write(0);edge_write(prg-1);edge_write(prg);edge_write(prg+8);',"""
   if(cfg!==(half^8) || total!==n)$fatal(1,"BEGIN %h %h",cfg,n);
   edge_write(0);
   for(int k=16384;k<n;k+=16384)begin edge_write(k-1);edge_write(k);end""")
    tb=tb.replace('addr=prg;addr<=n;addr+=n-prg','addr=16384;addr<=n;addr+=16384')
    return tb

def battery_tb(tb):
    tb=tb.replace('wire short_prg;', 'wire direct;').replace('endpoint(.mem_clk','endpoint(.ux_direct(direct),.mem_clk')
    tb=tb.replace('half<=0','half<=1').replace('4*half','8*half').replace('prg=262144;n=270336;',"""
   prg=262144;n=prg;
   restart();packet('h60,0,6);
   if(!spi_failed || loaded || running)$fatal(1,"invalid config accepted");""")
    tb=tb.replace('boot.loader.loaded_bytes=addr;', 'boot.loader.loaded_bytes=addr;boot.loader.low_full=(&addr[7:0]);')
    tb=tb.replace('edge_write(0);edge_write(prg-1);edge_write(prg);edge_write(prg+8);',"""
   if(direct!==half[0])$fatal(1,"BEGIN");
   edge_write(0);edge_write(16383);edge_write(16384);""")
    return tb.replace('addr=prg;addr<=n;addr+=n-prg','addr=16384;addr<=n;addr+=16384')

def registers(name):
    b=OUT/name
    bus=next(line for line in (b/'rtl/nes.v').read_text().splitlines() if line.startswith('assign prg_din ='))
    tb=(spi.TESTS/'cart1104_tb.sv').read_text().split(' initial begin')[0]
    tb=tb.replace("load(1'b0)","load(load)").replace("wren(1'b0)","wren(load)").replace("10'd0","10'd32").replace("64'd0","saved")
    tb=tb.replace('.prg_din(data)','.prg_din(prg_din)').replace(' cart_top dut(', """ bit load;
 bit [63:0] saved;
 wire [63:0] q;
 bit [12:0] lane;
 bit [3:0] cfg;
 wire prg_conflict,prg_conflict_d0;
 wire [7:0] dbus=data;
 wire [7:0] prg_din;
 bit [7:0] cpumem_din;
 """+bus+"""
 cart_top dut(.flags({44'd0,cfg,16'h8002}),.SaveStateBus_Dout(q),.Savestate_MAPRAMAddr(lane),
 .prg_conflict(prg_conflict),.prg_conflict_d0(prg_conflict_d0),""")
    tb+="""
 initial begin
  for(int m=0;m<16;m++)begin
   int mask;
   mask=(2 << (m>>2))-1;
   cfg=m;reset=1;tick();reset=0;tick();if(q!==0)$fatal;
   for(int i=0;i<16;i++)begin
    for(int j=0;j<16;j++)begin
     cpumem_din='hf0+j;
     write_reg('h8000+j,'hf0+i);
     if(q!==(i & mask & (cfg[1]?15:j)) || prg_conflict!==!cfg[1])$fatal(1,"bus %d",m);
     write_reg('hffff-j,'hf0+i);
     if(q!==(i & mask & (cfg[1]?15:j)))$fatal(1,"upper bus");
    end
    for(int j=0;j<16384;j++)begin
     addr='h8000+j;#1;if(!ok || prg!==(i&mask)*16384+j)$fatal(1,"page %d",m);
     addr='hc000+j;#1;if(!ok || prg!==mask*16384+j)$fatal(1,"fixed %d",m);
    end
    for(int k=1;k<8;k++)begin lane=k;#1;if(q!==0)$fatal;end
    lane=0;#1;saved=q;
    write_reg('h8000,15-i);wr=1;load=1;tick();wr=0;load=0;#1;if(q!==(i&mask))$fatal;
    write_reg('h7fff,0);if(q!==saved || ok || prg_conflict)$fatal;
   end
   for(int i=0;i<12288;i++)begin
    ppu=i;#1;
    if(!ca || a10!==(cfg[0]?ppu[10]:ppu[11]))$fatal;
    if(i<8192 && (chr!=='h200000+i || hint!==chr))$fatal;
    if(i>=8192 && chr!=='h3a0000+1024*a10+i%1024)$fatal;
   end
  end
  $display("PASS UxROM 16 configurations, direct and AND, fixed and switched banks, CHR RAM, H/V, save and restore");
  $finish;
 end
endmodule"""
    units=(b/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(b/'cart_nrom.sv').read_text()+'\n'
    if name=='uorb':
        tb=tb.replace('for(int m=0;m<16;m++)','for(int m=13;m<=15;m+=2)').replace(
            'if(q!==saved || ok || prg_conflict)$fatal;',"""if(q!==saved || !ok || prg_conflict)$fatal;
            for(int a=0;a<8192;a++)begin
             addr='h6000+a;wr=1;#1;
             if(!ok || prg_conflict || prg!=='h3c0000+a)$fatal;
             wr=0;#1;if(!ok || prg!=='h3c0000+a)$fatal;
            end""").replace('16 configurations','2 battery configurations with 8 KiB work RAM').replace('H/V','vertical')
    spi.run('registers-'+name,b,'cart1104_tb',units+tb,'',OUT=OUT)

def exercise(kind):
    if kind=='registers':
        for name in CARTS:registers(name)
    elif kind=='loader':
        spi.loader('unh',OUT=OUT,CARTS=CARTS,adapt=loader_tb)
        spi.loader('uorb',OUT=OUT,CARTS=CARTS,adapt=battery_tb)
    else:raise ValueError(kind)

if __name__=='__main__':
    for kind in sys.argv[1:] or ['registers','loader']:exercise(kind)
