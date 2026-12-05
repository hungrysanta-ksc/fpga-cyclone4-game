"""Run post-start checkpoint/restore and replay settled PPU pins."""
from prepare_cart1115 import *
from test_cart1102 import seed
from test_cart1105 import test
import loader_cart1102 as spi

def scene(key):
    state=seed(key,OUT=OUT)
    # At the first NMI handler opcode, T65 has already taken the edge.
    assert state[5*8+1]&0x20 and state[5*8]&16
    state[2*8+4]&=~8
    return state

def gameplay(key):
    test(key,OUT=OUT,CARTS=CARTS,GAMES=GAMES,scene=scene,ARGS=ARGS)

def display(key,*,OUT=OUT,GAMES=GAMES,edition=1115):
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    spi.run(f'replay-{edition}-'+key,OUT/GAMES[key][0],'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=OUT,pins=OUT/(key+'-pins.txt'))

def registers():
    for name in CARTS:
        board=OUT/name
        mmc1=name=='s1rom'
        top='cart1104_tb' if mmc1 else 'cart1105_tb'
        tb=(spi.TESTS/(top+'.sv')).read_text().replace('@MMC1@','1').replace('@P@','17').replace('@C@','18')
        if mmc1:
            tb=tb.replace("   addr='hffff;",'''   for(int mode=0;mode<4;mode++)begin
    shift5('h8000,12+mode);
    for(int page=0;page<4;page++)begin
     ppu='h2000+page*1024;#2;
     if(a10!==(mode==3?page[1]:mode==2?page[0]:mode[0]))$fatal(1,"MMC1 page");
    end
   end
   addr='hffff;''',1)
        else:
            tb=tb.replace("a10!==1)$fatal(1,\"horizontal reset", "a10!==0)$fatal(1,\"vertical reset")
            tb=tb.replace("   write_reg('ha001,'h80);",'''   for(int step=0;step<3;step++)begin
    if(step)write_reg('ha000,step==1);
    for(int page=0;page<4;page++)begin
     ppu='h2000+page*1024;#2;
     if(a10!==(step==1?page[1]:page[0]))$fatal(1,"MMC3 page");
    end
   end
   write_reg('ha001,'h80);''')
        units=(board/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'
        units+=(board/'cart_nrom.sv').read_text()+'\n'
        spi.run('registers-'+name,board,top,units+tb,'',OUT=OUT)

def extras():
    registers()
    for name in CARTS:spi.loader(name,OUT=OUT,CARTS=CARTS)

if __name__=='__main__':
    import sys
    for action in sys.argv[1:] or ['extras',*GAMES]:
        if action=='extras':extras()
        else:
            gameplay(action)
            display(action)
