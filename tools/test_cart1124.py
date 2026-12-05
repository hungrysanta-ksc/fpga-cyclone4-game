"""Test low PRG, mirrored 1 KiB CHR, IRQ, interrupted load and active stage."""
from prepare_cart1124 import *
from play_cart1124 import FRAME
from test_fme1103 import seed
from test_cart1105 import test
from test_cart1115 import display
import loader_cart1102 as spi
import sys

def scene(key):
    state=seed(key,OUT=OUT,frame_no=FRAME,work=False)
    state[2*8+4]&=~8
    return state

def exercise(kind):
    name='fm1'
    b=OUT/name
    if kind=='game':
        test('bat',scene=scene,ARGS=ARGS,**{k:ARGS[k] for k in ('OUT','CARTS','GAMES')})
    elif kind=='display':
        display('bat',OUT=OUT,GAMES=GAMES,edition=1124)
    elif kind=='loader':
        spi.loader(name,OUT=OUT,CARTS=CARTS)
    elif kind=='registers':
        tb=(spi.TESTS/'fme1103_tb.sv').read_text()
        tb=tb.replace('d*1024','(d&127)*1024').replace('(255-i)*1024','(127-i)*1024')
        tb=tb.replace('cmd(8,21);',"""for(int i=0;i<8;i++)for(int v=0;v<256;v++)begin
   ppu=i*1024;cmd(i,v);
   ppu=i*1024+1023;#1;if(pattern!==('h200000+(v&127)*1024+1023))$fatal(1,"mirrored CHR");
  end
  cmd(8,21);""")
        spi.run('registers-'+name,b,'fme1103_tb',tb,'cart_nrom',OUT=OUT)
    else:raise ValueError(kind)

if __name__=='__main__':
    for part in sys.argv[1:] or ['registers','loader','game','display']:exercise(part)
