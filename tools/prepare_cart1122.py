"""NES4 inventory and existing PCB profiles, keyed by CRC for test fixtures only."""
from prepare_cart1121 import ROOT, OUT as PRIOR, edit, Path, copytree
from zlib import crc32
OUT=PRIOR.with_name('nes-cart1122')
CARTS={'m4b':(0x95,18,17,0)}
GAMES={'genjin':('m4b',0x7a03f696)}
ROUTES={'m4b':OUT.with_name('nes-cart1104')}
SAMPLES={**GAMES,'momo':('uorb',0x69a50c6b)}
def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes4').glob('*.nes') if crc32(f.read_bytes())==SAMPLES[key][1])
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)


def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    src=link/'src'
    edit(src/'nes_cartridge_header.h',('''  if(c->mapper==4 && c->wiring==2 && c->prg_size==262144 &&
     (c->format==NES_INES ? c->work_ram<=1 : c->work_ram==0x70))return 0x95;''','''  if(c->mapper==4 && !(c->wiring&~2u) && c->prg_size==262144 &&
     (c->format==NES_INES ? c->work_ram<=1 :
        (c->wiring ? c->work_ram==0x70 : (c->work_ram==0 || c->work_ram==7))))return 0x95;'''))
    edit(src/'nes_mmc479.h',('nes_board_id>=0x96 && nes_board_id<=0x98','nes_board_id>=0x95 && nes_board_id<=0x98'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=src/name
        f.write_bytes(f.read_bytes().replace(b'debug1121',b'debug1122').replace(b'DEBUG1121',b'DEBUG1122').replace(b'edition=1121',b'edition=1122'))
    for f in src.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    for name,path in ROUTES.items():copytree(path/name,OUT/name,dirs_exist_ok=True)
    for mode in ('debug','release'):arm(mode)
