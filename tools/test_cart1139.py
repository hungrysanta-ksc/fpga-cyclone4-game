"""Drive the shipping MMC3 path from active game NMIs."""
from play_cart1139 import *
from test_cart1102 import seed
from test_cart1105 import test
import loader_cart1102 as spi
from test_cart1115 import display
import traceback


def scene(key):
    data=seed(key,OUT=OUT)
    assert data[40]&16
    data[20]&=~8
    return data
def playtest(key):
    if key=='loader':
        for n in CARTS:spi.loader(n,OUT=OUT,CARTS=CARTS)
        return
    if key=='registers':
        registers()
        return
    test(key,OUT=OUT,CARTS=CARTS,GAMES=GAMES,scene=scene,ARGS=ARGS)
    display(key,OUT=OUT,GAMES=GAMES,edition=1139)

def registers():
    for name in CARTS:
        board=OUT/name
        top='cart1105_tb'
        tb=(spi.TESTS/'cart1105_tb.sv').read_text().replace('@P@',str(CARTS[name][1])).replace('@C@',str(CARTS[name][2]))
        tb=tb.replace("a10!==1)$fatal(1,\"horizontal reset", "a10!==0)$fatal(1,\"vertical reset")
        tb=tb.replace("   write_reg('ha001,'h80);",'''   for(int step=0;step<3;step++)begin
    if(step)write_reg('ha000,step==1);
    for(int page=0;page<4;page++)begin
     ppu='h2000+page*1024;#2;
     if(a10!==(step==1?page[1]:page[0]))$fatal(1,"MMC3 page");
    end
   end
   write_reg('ha001,'h80);''')
        tb=tb.replace("   write_reg('ha001,'h80);",f'''   for(int swap=0;swap<2;swap++)begin
    for(int i=0;i<64;i++)begin
     write_reg('h8000,6+64*swap);write_reg('h8001,i);
     addr=swap?'hc000:'h8000;#2;
     if(prg!==((i<<13)&{2**CARTS[name][1]-1}))$fatal(1,"switchable bank");
     addr=swap?'h8000:'hc000;#2;
     if(prg!=={2**CARTS[name][1]-16384})$fatal(1,"second last bank");
     addr='hffff;#2;
     if(prg!=={2**CARTS[name][1]-1})$fatal(1,"last bank");
    end
   end
   write_reg('ha001,'h80);''')
        units=(board/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'
        units+=(board/'cart_nrom.sv').read_text()+'\n'
        spi.run('registers-'+name,board,top,units+tb,'',OUT=OUT)

if __name__=='__main__':
    failed=[]
    for k in sys.argv[1:] or ['registers','loader','sol','cup']:
        try:playtest(k)
        except Exception:
            (OUT/(k+'-error.log')).write_text(traceback.format_exc())
            failed.append(k)
    if failed:raise ValueError(failed)
