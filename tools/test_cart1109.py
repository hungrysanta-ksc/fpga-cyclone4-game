"""Use the unchanged 1104 S1ROM image with the Ghost Lion gameplay scene."""
from functools import partial
import sys
import loader_cart1102 as spi
from prepare_cart1109 import OUT,CARTS,GAMES,ARGS,rom
from test_cart1102 import seed
from test_cart1105 import test
from play_cart1102 import capture

scene=partial(seed,OUT=OUT)

def registers():
    board=OUT/'s1rom'
    units=(board/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'
    units+=(board/'cart_nrom.sv').read_text()+'\n'
    tb=(spi.TESTS/'cart1104_tb.sv').read_text().replace('@MMC1@','1')
    anchor='   $display("PASS MMC1'
    assert tb.count(anchor)==1
    tb=tb.replace(anchor,"""   tick();
   for(int pass=0;pass<3;pass++)begin
    shift5('he000,pass==1 ? 16 : 0);
    for(int k=0;k<8192;k++)begin
     addr='h6000+k;
     for(int rw=0;rw<2;rw++)begin
      wr=rw;#1;
      if(ok!==(pass!=1))$fatal(1,"RAM permission %h",addr);
      if(pass!=1 && prg!==('h3c0000+k))$fatal(1,"RAM address %h",prg);
     end
    end
    wr=0;addr='h5fff;#1;if(ok)$fatal(1,"below RAM");
   end
   $display("PASS MMC1 8192 read/write addresses enabled, disabled, re-enabled");
"""+anchor)
    spi.run('registers-s1rom',board,'cart1104_tb',units+tb,'',OUT=OUT)

def display():
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    spi.run('replay-1109-lion',OUT/'s1rom','replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=OUT,pins=OUT/'lion-pins.txt')

if __name__=='__main__':
    for key in sys.argv[1:] or ['registers','lion','display','loaders']:
        if key=='capture':capture('lion',3600,OUT=OUT,rom=rom)
        elif key=='registers':registers()
        elif key=='display':display()
        else:test(key,OUT=OUT,CARTS=CARTS,GAMES=GAMES,scene=scene,ARGS=ARGS)
