"""Update the SUROM raster and the matching firmware cartridge policies."""
from play_cart1136 import *
from prepare_cart1129 import copytree,edit
from shutil import copyfile

def board():
    p=OUT.with_name('nes-cart1134')
    b=OUT/'su'
    copytree(p/'su',b,dirs_exist_ok=True)
    for f in ('nes_sink_bridge165.sv','nes_sink_bus165.sv','nes_sink_spi165.sv'):
        assert (b/f).read_bytes()==(p/'unh'/f).read_bytes()
    for f in ('nes_native_raster181.sv','sink-program.hex'):copyfile(p/'unh'/f,b/f)
    copytree(SU/'m5',OUT/'m5',dirs_exist_ok=True)

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    edit(s/'nes_mmc479.h',('crc==0xc913299cu;', '''crc==0xc913299cu || crc==0x69ecbeaau;
}
// 0x84 already checks PRG size, mapper, battery, mirroring and absence of CHR ROM.
// Only remove the provisional CRC restriction for explicit 8K NVRAM + 8K CHR RAM.
static inline int nes_m5_ram_profile(const uint8_t *h){
 return h[7]==8 && !h[8] && !h[9] && h[10]==0x70 && h[11]==7;'''))
    crc='expected_crc' if mode=='debug' else '~crc'
    edit(s/('nes_h1_stm32.c' if mode=='debug' else 'nes_retail_preload1054.inc'),
         (f'nes_board_id==0x84 && {crc}!=0x9ac62bb9u',f'nes_board_id==0x84 && !nes_m5_ram_profile(header) && {crc}!=0x9ac62bb9u'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_bytes(f.read_bytes().replace(b'debug1135',b'debug1136').replace(b'DEBUG1135',b'DEBUG1136').replace(b'edition=1135',b'edition=1136'))
    for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
