"""128 + 128 KiB Sunsoft FME-7, no battery."""
from prepare_cart1123 import ROOT, OUT as PRIOR, edit, Path, copytree, crc32
OUT=PRIOR.with_name('nes-cart1124')
CARTS={'fm1':(0xa6,17,17,0)}
GAMES={'bat':('fm1',0x15f9a645)}
def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes4').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)


def board(name):
    b=OUT/name
    copytree(OUT.with_name('nes-cart1102')/'tf',b,dirs_exist_ok=True)
    f=b/'cart_nrom.sv'
    old=f.read_text()
    body=(ROOT/'tests/nes-functional/fme1103.svh').read_text()
    body=body.replace('256 KiB CHR','128 KiB CHR').replace("4'h8,hint,","5'h10,hint[6:0],").replace("4'h8,pattern,","5'h10,pattern[6:0],")
    f.write_text(old[old.index('module cart_top('):old.index('wire [18:0] game148_chr_offset;')]+body)
    edit(b/'nes_probe.sv',("64'd4","64'd69"))
    edit(b/'rtl/nes.v',("mr_int && prg_addr[15] && prg_allow",
         "mr_int && (prg_addr[15] || (prg_addr[15:13]==3'd3 && !prg_linaddr[21])) && prg_allow"))
    edit(b/'nes_rom_spi.sv',("snapshot<={8'h89","snapshot<={8'ha6"))

    # Preserve independent BG/OBJ clipping in PPUMASK bits 1 and 2.
    # Other unsupported modes and mid-line changes still require a checked raw row.
    edit(b/'nes_native_raster181.sv',
         ("((display_mask & 8'hef)!=8'h08 && (display_mask & 8'hef)!=8'h0e)", "(display_mask & 8'he9)!=8'h08"),
         ('display_mask[1]!=normal_mask[1]', 'display_mask[2:1]!=normal_mask[2:1]'),
         ('{2{line_mask[1]}}', 'line_mask[2:1]'))
    sink=OUT.with_name('nes-cart1106')/'m4sc/sink-program.hex'
    assert bytes.fromhex(sink.read_text())[0x1a40:0x1a44]==bytes.fromhex('48 29 f9 ff')
    (b/'sink-program.hex').write_bytes(sink.read_bytes())


def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    edit(s/'nes_cartridge_header.h',('c->prg_size==131072 && c->chr_size==262144 &&\n    (c->format==NES_20 ? c->work_ram==7 : c->work_ram<=1))return 0x93;',
         '''c->prg_size==131072 && (c->format==NES_20 ? c->work_ram==7 : c->work_ram<=1)){
    if(c->chr_size==262144)return 0x93;
    if(c->chr_size==131072)return 0xa6;
 }'''))
    edit(s/'nes_menu_diagnostic.c',(r'"unv\0";',r'"unv\0" "fm1\0";'),('index>=42','index>=43'))
    edit(s/'nes_mmc479.h',('return index<42;', 'return index<43;'),
         ('nes_board_id==0x93','nes_board_id==0xa6 || nes_board_id==0x93'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_bytes(f.read_bytes().replace(b'debug1123',b'debug1124').replace(b'DEBUG1123',b'DEBUG1124').replace(b'edition=1123',b'edition=1124'))
    for f in s.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    for name in CARTS:board(name)
    for mode in ('debug','release'):arm(mode)
