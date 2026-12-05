"""Initial mirroring on MMC1B and MMC3, without a new cartridge ID."""
from pathlib import Path
from shutil import copytree
from zlib import crc32
from prepare_cart1114 import OUT as PRIOR,ROOT,edit
from prepare_cart1104 import OUT as MMC1
from prepare_cart1106 import OUT as MMC3

OUT=PRIOR.with_name('nes-cart1115')
CARTS={'s1rom':(0x94,17,17,0),'m4sv':(0x97,17,18,1)}
GAMES={'tsubasa':('s1rom',0xea88edcf),'ultra':('m4sv',0xf4dd92e5)}
def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes3').glob('*.nes')
                if crc32(f.read_bytes())==GAMES[key][1])
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def boards():
    copytree(MMC1/'s1rom',OUT/'s1rom',dirs_exist_ok=True)
    b=OUT/'m4sv'
    copytree(MMC3/'m4sc',b,dirs_exist_ok=True)
    # Keep the existing SPI identity and avoid crossing a new live flag into the NES clock.
    edit(b/'cart_nrom.sv',(".flags(32'd4)",".flags(32'd16388)"))

    # count_update already excludes incomplete releases. The fixed 384 KiB
    # image never reaches bit 19, even at the terminal byte.
    edit(b/'nes_rom_loader.sv',
         ('!active_reset && phase[RELEASE] && !stop;', '!active_reset && !accepted_load_begin && !stop;'),
         ('count_begin && load_chr32 && !active_reset','accepted_load_begin && load_chr32 && !active_reset && !stop'),
         ("loaded_bytes[19]<=loaded_bytes[19] ^ (&loaded_bytes[18:0]);","loaded_bytes[19]<=1'b0;"))

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    src=link/'src'
    edit(src/'nes_cartridge_header.h',
         ('c->mapper==1 && !(c->wiring&~2u) && c->prg_size==131072','c->mapper==1 && !(c->wiring&~3u) && c->prg_size==131072'),
         ('(c->wiring ? c->work_ram==0x70 :','((c->wiring&2) ? c->work_ram==0x70 :'),
         ('c->mapper==4 && !c->submapper && !(c->wiring&~2u) && !c->pattern_ram',
          'c->mapper==4 && !c->submapper && !(c->wiring&~3u) && !c->pattern_ram &&\n    (!(c->wiring&1) || (c->prg_size==131072 && c->chr_size==262144))'))
    edit(src/'nes_menu_diagnostic.c',
         ('while(index--){while(*board++){}}','while(index--){while(*board++){}}\n    if(id==0x97 && (header[6]&1u))board="m4sv";'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=src/name
        f.write_text(f.read_text().replace('debug1114','debug1115'))
    for f in src.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    boards()
    for mode in ('debug','release'):arm(mode)
