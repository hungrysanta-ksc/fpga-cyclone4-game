"""NMI checkpoint with UNROM bank state and live display pins."""
from prepare_cart1123 import *
from test_cart1102 import seed
from test_cart1105 import test
import test_cart1110 as ux
import sys
import loader_cart1102 as spi

def scene(key):
    state=seed(key,OUT=OUT)
    assert state[5*8+1]&0x20 and state[5*8]&16
    state[2*8+4]&=~8
    return state

def gameplay(key):
    name=GAMES[key][0]
    test(key,scene=scene,OUT=OUT,CARTS={name:CARTS[name]},GAMES=GAMES,ARGS=ARGS)
    display(key)

def following(key):
    # The game updates CHR RAM during NMI before the displayed scanlines.
    return seed(key,OUT=OUT/'following')

def display(key):
    ux.display(OUT=OUT,board=OUT/GAMES[key][0],scene=following,key=key,edition=1123)

def conflict(name):
    b=OUT/name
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
    if(prg!==((v&r&7)<<14))$fatal(1,"conflict %d %d %h",v,r,prg);
   end
  $display("PASS 131072 UxROM AND writes");$finish;
 end
endmodule'''
    spi.run('conflict-'+name,b,'cart1104_tb',units+tb,'',OUT=OUT)


def extras():
    for name,(_,p,_,vertical) in CARTS.items():
        conflict(name)
        ux.registers(board=OUT/name,OUT=OUT,unrom=True,vertical=vertical)
        ux.loader(board=OUT/name,OUT=OUT,size=1<<p)


if __name__=='__main__':
    for key in sys.argv[1:] or ['extras','contra','air']:
        if key=='extras':extras()
        elif key=='display':
            for game in GAMES:display(game)
        else:gameplay(key)
