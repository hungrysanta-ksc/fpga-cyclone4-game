"""Independent left windows on CHR RAM UxROM and legacy SUROM resolution."""
from play_cart1134 import *
from prepare_cart1129 import edit,copytree
from shutil import copyfile

def board():
    b=OUT/'unh'
    copytree(UX/'unh',b,dirs_exist_ok=True)
    copytree(SU/'su',OUT/'su',dirs_exist_ok=True)
    # Retain the blank-row and mid-line integrity checks on the RAM capture path.
    edit(b/'nes_native_raster181.sv',
         (' || (display_mask[4] && display_mask[2]!=display_mask[1])',''),
         ('display_mask[1]!=normal_mask[1]','display_mask[2:1]!=normal_mask[2:1]'),
         ('{2{line_mask[1]}}',"(line_mask[3] ? line_mask[2:1] : 2'b00)"),
         ('line_mask==0 &&',"(line_mask & 8'hf9)==0 &&"),
         ('display_mask!=0 &&',"(display_mask & 8'hf9)!=0 &&"))
    source=OUT.with_name('nes-cart1124')/'fm1'
    for f in ('nes_sink_bridge165.sv','nes_sink_bus165.sv','nes_sink_spi165.sv'):
        assert (b/f).read_bytes()==(source/f).read_bytes()
    copyfile(source/'sink-program.hex',b/'sink-program.hex')

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    edit(s/'nes_mmc479.h',('#include <stdint.h>','''#include <stdint.h>
// Only ambiguous iNES 512K MMC1 with battery and unspecified RAM uses this correction.
static inline int nes_legacy_surom(uint32_t crc){
 return crc==0xa1489f3eu || crc==0xc913299cu;
}'''))
    if mode=='debug':
        edit(s/'nes_h1_stm32.c',('nes_content_crc==0xa1489f3eu','nes_legacy_surom(nes_content_crc)'),
             ('expected_crc==0xa1489f3eu','nes_legacy_surom(expected_crc)'))
    else:
        edit(s/'nes_retail_preload1054.inc',('~crc==0xa1489f3eu','nes_legacy_surom(~crc)'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_bytes(f.read_bytes().replace(b'debug1133',b'debug1134').replace(b'DEBUG1133',b'DEBUG1134').replace(b'edition=1133',b'edition=1134'))
    for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
