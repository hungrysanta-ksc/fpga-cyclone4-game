"""Vertical UxROM, 256 KiB PRG and 8 KiB CHR RAM, no cartridge WRAM."""
from pathlib import Path
from shutil import copytree
from zlib import crc32
from prepare_cart1109 import OUT as PRIOR,ROOT,edit

OUT=PRIOR.with_name('nes-cart1110')
CARTS={'uorom':(0x9a,18,13,1)}
GAMES={'duck':('uorom',0x2c0bab06)}

def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes2').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])

ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def board():
    b=OUT/'uorom'
    copytree(OUT.with_name('nes-cart1092')/'m1',b,dirs_exist_ok=True)
    edit(b/'nes_rom_spi.sv',("snapshot<={8'h85","snapshot<={8'h9a"))
    edit(b/'nes_probe.sv',("64'h8001","64'hc002"))
    f=b/'cart_nrom.sv'
    ports=f.read_text().split('wire [25:0] mapper_state;')[0]
    assert ports.count('module cart_top')==1 and ports.endswith(');\n\n\n')
    f.write_text(ports.replace('Mapper4','UxROM')+(ROOT/'tests/nes-functional/uorom1110.svh').read_text())

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    anchor=' if(c->format==NES_20 && c->mapper==4 && c->submapper==1'
    edit(s/'nes_cartridge_header.h',(anchor,""" /* Legacy unspecified conflicts follow the CPU latch. Never claim AND wiring. */
 if(c->mapper==2 && c->wiring==1 && c->prg_size==262144 && !c->chr_size &&
    (c->format==NES_INES ? c->work_ram<=1 :
       (c->submapper<=1 && !c->work_ram && c->pattern_ram==7)))return 0x9a;
"""+anchor))
    edit(s/'nes_menu_diagnostic.c',(r'"hkrom\0";',r'"hkrom\0" "uorom\0";'),('index>=30','index>=31'))
    edit(s/'nes_mmc479.h',('return index<30;', 'return index<31;'),
         ('nes_board_id==0x93 ||','nes_board_id==0x93 || nes_board_id==0x9a ||'),
         ('index<22 && ((0x2c5f52u','index<31 && ((0x402c5f52u'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_text(f.read_text().replace('debug1109','debug1110'))
    for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
