"""Build a vertical-reset MMC3 with two 256 KiB ROMs and optional battery."""
from play_cart1138 import *
from prepare_cart1129 import edit
from shutil import copyfile

def board():
    b=OUT/'m4lv'
    copytree(PRIOR/'paired',b,dirs_exist_ok=True)
    large=OUT.with_name('nes-cart1106')/'m4lc'
    copyfile(large/'nes_rom_boot.sv',b/'nes_rom_boot.sv')
    edit(b/'cart_nrom.sv',("21'h1ffff","21'h3ffff"))
    edit(b/'nes_probe.sv',("21'h01ffff","21'h03ffff"))
    edit(b/'nes_rom_spi.sv',("snapshot<={8'h97","snapshot<={8'h98"))
    edit(b/'nes_source_epoch207.sv',("20'h60000","20'h80000"))
    edit(b/'nes_rom_service.sv',("cpumem_addr<25'h20000","cpumem_addr<25'h40000"))
    edit(b/'nes_rom_loader.sv',("20'h60000","20'h80000"),
         ("(|loaded_bytes[19:17])","loaded_bytes[18]"),
         ("{4'h8,loaded_bytes[18],loaded_bytes[16:0]}","{4'h8,loaded_bytes[17:0]}"),
         ("loaded_bytes[19]<=1'b0;","loaded_bytes[19]<=loaded_bytes[19] ^ (&loaded_bytes[18:0]);"))


def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    edit(s/'nes_cartridge_header.h',
        ('for(unsigned i=10;i<16;i++) if(h[i] &&','''/* Legacy iNES signature in reserved bytes 11..15 only.
   * Preserve MMC, mirroring, RAM count and region checks. */
  unsigned ni21=!memcmp(h+11,"NI2.1",5);
  for(unsigned i=10;i<16;i++) if(h[i] && !(ni21 && i>=11) &&'''),
        ('(!(c->wiring&1) || (c->prg_size==131072 && c->chr_size==262144))',
         '(!(c->wiring&1) || c->chr_size==262144)'))
    edit(s/'nes_menu_diagnostic.c',('board="m4sv";','''board="m4sv";
    if(id==0x98 && (header[6]&1u))board="m4lv";'''))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_bytes(f.read_bytes().replace(b'debug1137',b'debug1138').replace(b'DEBUG1137',b'DEBUG1138').replace(b'edition=1137',b'edition=1138'))
    for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
