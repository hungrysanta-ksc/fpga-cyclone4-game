"""Allow battery-backed 128+128 KiB MMC1B on the existing 0x94 route."""
from pathlib import Path
from shutil import copytree
from zlib import crc32
from prepare_cart1108 import OUT as PRIOR, ROOT, edit
from prepare_cart1104 import OUT as BASE, CARTS as BOARDS

OUT=PRIOR.with_name('nes-cart1109')
CARTS={'s1rom':BOARDS['s1rom']}
GAMES={'lion':('s1rom',0x5d83c1e5)}

def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes2').glob('*.nes')
                if crc32(f.read_bytes())==GAMES[key][1])

ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    src=link/'src'
    edit(src/'nes_cartridge_header.h',
         ("""if(c->mapper==1 && !c->wiring && c->prg_size==131072 &&
     (c->format==NES_INES ? c->work_ram<=1 : (c->work_ram==0 || c->work_ram==7)))return 0x94;""",
          """if(c->mapper==1 && !(c->wiring&~2u) && c->prg_size==131072 &&
     (c->format==NES_INES ? c->work_ram<=1 :
       (c->wiring ? c->work_ram==0x70 : (c->work_ram==0 || c->work_ram==7))))return 0x94;"""))
    edit(src/'nes_mmc479.h',
         ("""nes_board_id==0x93 || nes_board_id==0x94 ||
        (nes_board_id>=0x96 && nes_board_id<=0x98 && !nes_cart_battery);""",
          """nes_board_id==0x93 ||
        (!nes_cart_battery && (nes_board_id==0x94 || (nes_board_id>=0x96 && nes_board_id<=0x98)));"""))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=src/name
        f.write_text(f.read_text().replace('debug1108','debug1109'))
    for f in src.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    copytree(BASE/'s1rom',OUT/'s1rom',dirs_exist_ok=True)
    for mode in ('debug','release'):arm(mode)
