"""Drive the shipping Taito path from active game NMIs."""
from play_cart1141 import *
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
    assert row[8]&8 and row[10] in (0,1) and not any(row[12:15])
    a,b,c,d,e,f,p,q=row[-8:]
    assert not (a&1 or b&1)
    banks=(p&15)|((q&15)<<4)|((a>>1)<<8)|((b>>1)<<15)|(c<<22)|(d<<30)|(e<<38)|(f<<46)|(row[10]<<54)
    struct.pack_into('<QQ',data,33*8,banks,0)
    data[20]&=~8
    return data
def playtest(key):
    if key in ('entry','over','endgame'):
        from test_cart1102 import run
        games={key:GAMES['don']}
        run(key,OUT=OUT,CARTS=CARTS,GAMES=games,seed=scene,rom=lambda _:rom('don'),pins_only=True)
        display(key,OUT=OUT,GAMES=games,edition=1141)
        return
    if key=='controls':
        for k in ('entry','over','endgame'):
            tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
            files='nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201'
            cases=[('before',PRIOR,'')]
            if k=='entry':cases.extend([('bgchange',OUT,"display_mask[1]=0;"),('objchange',OUT,"display_mask[4]=1;")])
            for case,board,override in cases:
                src=tb.replace('scroll_access}=v;', "scroll_access}=v; if(scanline>=221)begin "+override+" end")
                log=spi.run(case+'-'+k,board/'t48x','replay1106',src,files,OUT=OUT,pins=OUT/(k+'-pins.txt'))
                assert 'valid=0' in log and 'patcherr=00' not in log
        return
    if key=='edge':
        from edge_cart1141 import edge
        for root in (PRIOR,OUT):edge(root/'t48x')
        return
    if key=='loader':
        spi.loader("t48x",OUT=OUT,CARTS=CARTS,adapt=config)
        return
    if key=='registers':
        registers()
        return
    test(key,OUT=OUT,CARTS=CARTS,GAMES=GAMES,scene=scene,ARGS=ARGS)
    display(key,OUT=OUT,GAMES=GAMES,edition=1141)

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
    for k in sys.argv[1:] or ['entry','over','endgame','controls','edge','registers','loader','don','don2']:
        try:playtest(k)
        except Exception:
            (OUT/(k+'-error.log')).write_text(traceback.format_exc())
            failed.append(k)
    if failed:raise ValueError(failed)
