"""Non-battery 512 KiB PRG / 1 MiB CHR ExROM using the existing wide board."""
from pathlib import Path
from shutil import copytree
from zlib import crc32
from prepare_cart1111 import OUT as PRIOR,ROOT,edit
from prepare_exrom1097 import OUT as BASE

OUT=PRIOR.with_name('nes-cart1112')
CARTS={'ex5w':(0x90,19,20,0)}
GAMES={'dream':('ex5w',0x9f0e59b5)}

def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes2').glob('*.nes')
                if crc32(f.read_bytes())==GAMES[key][1])

ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    src=link/'src'
    anchor=' if(c->format==NES_20 && c->mapper==3 && c->submapper==2'
    edit(src/'nes_cartridge_header.h',(anchor,""" if(c->format==NES_INES && !c->diskdude && c->mapper==5 && !c->wiring &&
    c->prg_size==524288 && c->chr_size==1048576 && c->work_ram==1)return 0x90;
"""+anchor))
    edit(src/'nes_mmc479.h',('(!nes_cart_battery && (nes_board_id==0x94',
                              '(!nes_cart_battery && (nes_board_id==0x90 || nes_board_id==0x94'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=src/name
        f.write_text(f.read_text().replace('debug1111','debug1112'))
    for f in src.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    copytree(BASE/'ex5w',OUT/'ex5w',dirs_exist_ok=True)
    for mode in ('debug','release'):arm(mode)
