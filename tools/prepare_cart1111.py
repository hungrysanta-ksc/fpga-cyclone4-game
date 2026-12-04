"""NES 2.0 CNROM, submapper 2. 32 KiB PRG and 128 KiB CHR."""
from pathlib import Path
from shutil import copytree
from zlib import crc32
from prepare_cart1110 import OUT as PRIOR,ROOT,edit

OUT=PRIOR.with_name('nes-cart1111')
CARTS={'cn128':(0x9b,15,17,1)}
GAMES={'friday':('cn128',0x38dcf231)}

def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes2').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])

ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def board():
    b=OUT/'cn128'
    copytree(OUT.with_name('nes-cart1102')/'m3',b,dirs_exist_ok=True)
    f=b/'cart_nrom.sv'
    ports=f.read_text().split('wire [19:0] prg;')[0]
    assert ports.count('module cart_top')==1 and ports.rstrip().endswith(');')
    f.write_text(ports+(ROOT/'tests/nes-functional/cnrom1111.svh').read_text())
    edit(b/'nes_rom_spi.sv',("snapshot<={8'h81","snapshot<={8'h9b"))
    edit(b/'nes_probe.sv',("20'h07fff","20'h1ffff"))
    edit(b/'nes_source_epoch207.sv',("20'h10000","20'h28000"))
    edit(b/'nes_rom_service.sv',("22'h208000","22'h220000"))
    # CHR starts after 32 KiB. The two high CHR bits wrap at the last
    # quarter. Keep the low 15 bits untouched in both directions.
    edit(b/'nes_rom_loader.sv',("20'h10000","20'h28000"),
        ("wire [21:0] byte_address=loaded_bytes[15]?22'h200000+{7'd0,loaded_bytes[14:0]}:{2'd0,loaded_bytes};",
         """wire pattern=|loaded_bytes[17:15];
 wire [21:0] byte_address=pattern ? {5'h10,loaded_bytes[16:15]-2'd1,loaded_bytes[14:0]} : {2'd0,loaded_bytes};"""),
        ("loaded_bytes[15]?byte_address","pattern?byte_address"))
    edit(b/'nes_rom_boot.sv',("20'h10000","20'h28000"),
        ("check_address[15] ?","(|check_address[17:15]) ?"),
        ("(22'h200000 | check_address[14:0])","{5'h10,check_address[16:15]-2'd1,check_address[14:0]}"),
        ("(raw_check_address[21] ? 20'h08000 : 20'd0) | raw_check_address[14:0]",
         "raw_check_address[21] ? {2'd0,{1'b0,raw_check_address[16:15]}+3'd1,raw_check_address[14:0]} : {5'd0,raw_check_address[14:0]}"))
    # Conflict reads use the same tagged byte as normal reads. Wait one
    # tick BEFORE cart_ce; the mapper write itself must never be replayed.
    edit(b/'rtl/nes.v',
        ('div_cpu==11 && !ppu_ce &&\n                mr_int && prg_addr[15] && prg_allow;',
         """!ppu_ce && prg_addr[15] &&
                ((div_cpu==11 && mr_int && prg_allow) || (div_cpu==9 && mw_int));"""),
        ('assign rom_cpu_address_valid=mr_int && prg_addr[15] && prg_allow;',
         'assign rom_cpu_address_valid=prg_addr[15] && ((mr_int && prg_allow) || mw_int);'),
        ('assign rom_cpu_sample=!sprite_wait &&', 'assign rom_cpu_sample=(cart_ce && prg_write && prg_addr[15]) || !sprite_wait &&'),
        ('game158_preview_write(mw_int &&','game158_preview_write(mw_int && cart_cpu_ready &&'))

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    anchor=' if(c->format==NES_20 && c->mapper==4 && c->submapper==1'
    edit(s/'nes_cartridge_header.h',(anchor,""" if(c->format==NES_20 && c->mapper==3 && c->submapper==2 && c->wiring==1 &&
    c->prg_size==32768 && c->chr_size==131072 && !c->work_ram && !c->pattern_ram)return 0x9b;
"""+anchor))
    edit(s/'nes_menu_diagnostic.c',(r'"uorom\0";',r'"uorom\0" "cn128\0";'),('index>=31','index>=32'))
    edit(s/'nes_mmc479.h',('return index<31;', 'return index<32;'),
         ('nes_board_id==0x9a ||','nes_board_id==0x9a || nes_board_id==0x9b ||'))
    edit(s/'nes_savefile.c',('return ((nes_board_id==0x81','return ((nes_board_id==0x9b && id.rom_bytes==0x28000u) || (nes_board_id==0x81'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_text(f.read_text().replace('debug1110','debug1111'))
    for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
