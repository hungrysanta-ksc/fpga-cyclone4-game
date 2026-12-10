"""UNROM 128 KiB. Static CIRAM wiring, bus conflicts and no work RAM."""
from prepare_cart1122 import ROOT, OUT as PRIOR, edit, Path, copytree, crc32
OUT=PRIOR.with_name('nes-cart1123')
CARTS={'unh':(0xa4,17,13,0),'unv':(0xa5,17,13,1)}
GAMES={'air':('unh',0x8db59be8),'contra':('unv',0xc50a8304)}
def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes4').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)


def board(name):
    ident,p,c,vertical=CARTS[name]
    b=OUT/name
    copytree(OUT.with_name('nes-cart1116')/'uorb',b,dirs_exist_ok=True)
    edit(b/'nes_rom_spi.sv',("snapshot<={8'h9d",f"snapshot<={{8'h{ident:02x}"))
    edit(b/'nes_probe.sv',("21'h03ffff","21'h01ffff"))
    if not vertical:edit(b/'nes_probe.sv',("64'hc002","64'h8002"))
    for file in ('nes_rom_loader','nes_rom_boot','nes_source_epoch207'):
        edit(b/(file+'.sv'),("20'h40000","20'h20000"))
    edit(b/'nes_rom_loader.sv',("12'h3ff","12'h1ff"))
    edit(b/'nes_rom_service.sv',("cpumem_addr<25'h40000","cpumem_addr<25'h20000"))
    edit(b/'cart_nrom.sv',('Four-bit UxROM','Three-bit UNROM'),
         ('reg [3:0] page','reg [2:0] page'),('SaveStateBus_Din[3:0]','SaveStateBus_Din[2:0]'),
         ('page<=prg_din[3:0]','page<=prg_din[2:0]'),("60'd0,page","61'd0,page"),
         ("wire work_ram=prg_ain[15:13]==3'b011;",""),
         ("                work_ram ? (25'h3c0000 | prg_ain[12:0]) :\n",""),
         ("prg_allow=work_ram || ","prg_allow="),
         ("{7'd0,(prg_ain[14] ? 4'hf : page)","{8'd0,(prg_ain[14] ? 3'h7 : page)"))
    if not vertical:
        edit(b/'cart_nrom.sv',('vram_a10=chr_ain_orig[10]','vram_a10=chr_ain_orig[11]'),
             ("{11'h740,chr_ain_orig[10:0]}","{11'h740,chr_ain_orig[11],chr_ain_orig[9:0]}"))


def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    anchor=' /* Legacy unspecified conflicts'
    edit(s/'nes_cartridge_header.h',(anchor,""" /* 8 x 16 KiB UNROM, no external CPU RAM. The ROM drives latch writes. */
 if(c->mapper==2 && c->wiring<=1 && c->prg_size==131072 && !c->chr_size &&
    !c->diskdude && !c->work_ram && (c->format==NES_INES ||
    ((c->submapper==2 || c->submapper==0) && c->pattern_ram==7)))return 0xa4+c->wiring;
"""+anchor))
    edit(s/'nes_menu_diagnostic.c',(r'"m12\0";',r'"m12\0" "unh\0" "unv\0";'),('index>=40','index>=42'))
    edit(s/'nes_mmc479.h',('return index<40;', 'return index<42;'),
         ('return nes_board_id==0xa1','return (nes_board_id&0xfe)==0xa4 || nes_board_id==0xa1'),
         ('return index==35','return (index&~1u)==40 || index==35'))
    edit(s/'nes_savefile.c',('nes_board_id==0x8a && id.rom_bytes==0x20000u',
         '((nes_board_id&0xfe)==0xa4 || nes_board_id==0x8a) && id.rom_bytes==0x20000u'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_bytes(f.read_bytes().replace(b'debug1122',b'debug1123').replace(b'DEBUG1122',b'DEBUG1123').replace(b'edition=1122',b'edition=1123'))
    for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    for name in CARTS:board(name)
    for mode in ('debug','release'):arm(mode)
