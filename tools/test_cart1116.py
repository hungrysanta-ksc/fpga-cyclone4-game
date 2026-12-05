"""NMI checkpoint with UxROM/TxSROM bank state and live display pins."""
from prepare_cart1116 import *
from test_cart1102 import seed
from test_cart1105 import test
import test_cart1110 as ux
import test_cart1115 as mm
import loader_cart1102 as spi

def scene(key):
    state=seed(key,OUT=OUT)
    assert state[5*8+1]&0x20 and state[5*8]&16
    state[2*8+4]&=~8
    return state

def gameplay(key):
    name=GAMES[key][0]
    test(key,scene=scene,OUT=OUT,CARTS={name:CARTS[name]},GAMES=GAMES,ARGS=ARGS)
    if key=='argos':ux.display(OUT=OUT,board=OUT/name,scene=scene,key=key,edition=1116)
    else:mm.display(key,OUT=OUT,GAMES=GAMES,edition=1116)

def conflict():
    # Captured writes happen to match the ROM byte. Also exercise unequal
    # drivers through the expression from the routed NES bus and real latch.
    b=OUT/'uorb'
    logic=next(l for l in (b/'rtl/nes.v').read_text().splitlines() if l.startswith('assign prg_din ='))
    units=(b/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(b/'cart_nrom.sv').read_text()+'\n'
    tb=(spi.TESTS/'cart1104_tb.sv').read_text().split(' initial begin')[0]
    tb=tb.replace(' cart_top dut(',''' wire [7:0] prg_din,dbus;
 bit [7:0] cpumem_din;
 wire prg_conflict,prg_conflict_d0;
 assign dbus=data;
 '''+logic+'''
 cart_top dut(.prg_conflict(prg_conflict),.prg_conflict_d0(prg_conflict_d0),''').replace('.prg_din(data)', '.prg_din(prg_din)')
    tb+=''' initial begin
  tick();reset=0;tick();
  for(int base=0;base<2;base++)
   for(int v=0;v<256;v++)for(int r=0;r<256;r++)begin
    cpumem_din=r;
    write_reg(base?'hc001:'h8001,v);
    addr='h8000;#1;
    if(prg!==((v&r&15)<<14))$fatal(1,"conflict %d %d %h",v,r,prg);
   end
  $display("PASS 131072 UxROM AND writes");$finish;
 end
endmodule'''
    spi.run('conflict-uorb',b,'cart1104_tb',units+tb,'',OUT=OUT)

def extras():
    conflict()
    b=OUT/'uorb'
    ux.registers(board=b,OUT=OUT,battery=True)
    ux.loader(board=b,OUT=OUT)
    b=OUT/'txs'
    tb=(spi.TESTS/'cart1105_tb.sv').read_text().replace('@P@','18').replace('@C@','18')
    tb=tb[:tb.index("   ppu='h2800;")]+"""   for(int mode=0;mode<2;mode++)begin
    for(int layout=0;layout<16;layout++)begin
     for(int regno=0;regno<(mode?4:2);regno++)begin
      write_reg('h8000,128*mode+(mode?2:0)+regno);
      write_reg('h8001,(layout[regno]<<7)+2*regno);
     end
     for(int bit0=0;bit0<2;bit0++)begin
      write_reg('ha000,bit0);
      for(int k=0;k<4;k++)begin
       ppu='h2000+1024*k+123;#2;
       if(a10!==layout[mode?k:k/2] || chr!=='h3a007b+1024*a10)$fatal(1,"CIRAM mode %d layout %d k %d a10=%d",mode,layout,k,a10);
      end
     end
    end
   end
"""+tb[tb.index("   write_reg('ha001,"):]
    units=(b/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(b/'cart_nrom.sv').read_text()+'\n'
    spi.run('registers-txs',b,'cart1105_tb',units+tb.replace('reset mirror, switch','TxSROM CIRAM routing'),'',OUT=OUT)
    spi.loader('txs',OUT=OUT,CARTS=CARTS)

if __name__=='__main__':
    import sys
    for key in sys.argv[1:] or [*GAMES,'extras']:
        if key=='extras':extras()
        else:gameplay(key)
