"""Use the proven independent left-edge windows on S1ROM."""
from play_cart1128 import *
from shutil import copytree,copyfile

def board():
    b=OUT/'s1rom'
    copytree(MMC1/'s1rom',b,dirs_exist_ok=True)
    source=OUT.with_name('nes-cart1124')/'fm1'
    for f in ('nes_sink_bridge165.sv','nes_sink_bus165.sv','nes_sink_spi165.sv'):
        assert (b/f).read_bytes()==(source/f).read_bytes()
    for f in ('nes_native_raster181.sv','sink-program.hex'):
        copyfile(source/f,b/f)

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=link/'src'/name
        f.write_bytes(f.read_bytes().replace(b'debug1127',b'debug1128').replace(b'DEBUG1127',b'DEBUG1128').replace(b'edition=1127',b'edition=1128'))
    (link/'src/nes_h1_stm32.c').touch()

if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
