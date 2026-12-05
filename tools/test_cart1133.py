"""Seed a real first round, verify native SAVE and interrupted restore."""
from prepare_cart1133 import *
from test_cart1102 import seed
from test_cart1105 import test
from test_cart1115 import display
import loader_cart1102 as spi
import sys,struct

def scene(key):
    state=seed(key,OUT=OUT)
    row=list(map(int,(OUT/(key+'.trace')).read_bytes().split(b'\n',1)[0].split()))
    assert row[0]==(750 if key=="entry" else 1200) and row[8]==30 and row[10]==1 and row[13]==0
    a,b,c,d,e,f,p,q=row[-8:]
    assert not (a&1 or b&1) and max(c,d,e,f)<128 and max(p,q)<16
    banks=p|(q<<4)|((a>>1)<<8)|((b>>1)<<14)|(c<<20)|(d<<27)|(e<<34)|(f<<41)|(1<<48)
    struct.pack_into('<QQ',state,33*8,banks,0)
    state[2*8+4]&=~8
    return state

def config(tb):
    return tb.replace('half<=0','half<=3').replace('wire short_prg;', 'wire [1:0] cfg;').replace(
        'endpoint(.mem_clk','endpoint(.taito_config(cfg),.mem_clk').replace('   edge_write(0);', '''   if(cfg!=={half[0],half[1]})$fatal(1,"BEGIN flags");
   edge_write(0);''')

if __name__=='__main__':
    for kind in sys.argv[1:] or ['registers','loader','game','display','entry']:
        if kind=='game':test('bubble',scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES)
        elif kind=='display':display('bubble',OUT=OUT,GAMES=GAMES,edition=1133)
        elif kind=='entry':
            from test_cart1102 import run
            pair={'entry':GAMES['bubble']}
            run('entry',OUT=OUT,CARTS=CARTS,GAMES=pair,seed=scene,rom=lambda _:rom('bubble'),pins_only=True)
            display('entry',OUT=OUT,GAMES=pair,edition=1133)
        elif kind=='registers':spi.run('registers-t48',OUT/'t48','taito1133_tb',
            (spi.TESTS/'taito1133_tb.sv').read_text(),'cart_nrom',OUT=OUT)
        elif kind=='loader':spi.loader('t48',OUT=OUT,CARTS=CARTS,adapt=config)
        else:raise ValueError(kind)
