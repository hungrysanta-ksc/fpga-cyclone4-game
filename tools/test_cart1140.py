"""Drive the shipping Taito path from active game NMIs."""
from play_cart1140 import *
from test_cart1133 import config
from test_cart1102 import seed
from test_cart1105 import test
import loader_cart1102 as spi
from test_cart1115 import display
import traceback


def scene(key):
    data=seed(key,OUT=OUT)
    import struct
    row=list(map(int,(OUT/(key+'.trace')).read_bytes().splitlines()[0].split()))
    assert row[8]&24==24 and row[10] in (0,1) and not any(row[12:15])
    a,b,c,d,e,f,p,q=row[-8:]
    assert not (a&1 or b&1)
    banks=(p&15)|((q&15)<<4)|((a>>1)<<8)|((b>>1)<<15)|(c<<22)|(d<<30)|(e<<38)|(f<<46)|(row[10]<<54)
    struct.pack_into('<QQ',data,33*8,banks,0)
    data[20]&=~8
    return data
def playtest(key):
    if key=='loader':
        spi.loader("t48x",OUT=OUT,CARTS=CARTS,adapt=config)
        return
    if key=='registers':
        registers()
        return
    test(key,OUT=OUT,CARTS=CARTS,GAMES=GAMES,scene=scene,ARGS=ARGS)
    display(key,OUT=OUT,GAMES=GAMES,edition=1140)

def registers():
    tb=(spi.TESTS/'taito1133_tb.sv').read_text().replace('&127','&255').replace("'h21fc00","'h23fc00")
    tb=tb.replace("   addr='h6000;",'''   snapshot();reset=1;tick();reset=0;restore();
   for(int k=0;k<8;k++)begin
    ppu=k*1024;#1;
    if(pattern!==('h200000+1024*(k<4?254+k%2:255)))$fatal(1,"wide restore");
   end
   addr='h6000;''')
    spi.run('registers-t48x',OUT/'t48x','taito1133_tb',tb,'cart_nrom',OUT=OUT)

if __name__=='__main__':
    failed=[]
    for k in sys.argv[1:] or ['registers','loader','don','don2']:
        try:playtest(k)
        except Exception:
            (OUT/(k+'-error.log')).write_text(traceback.format_exc())
            failed.append(k)
    if failed:raise ValueError(failed)
