"""Generate the 128+256 KiB FME-7 board and both firmware variants."""
from shutil import copytree
from prepare_cart1102 import OUT as PRIOR,ROOT,edit

OUT=PRIOR.with_name('nes-cart1103')
BOARD=OUT/'fme'
CARTS={'fme':(0x93,17,18,0)}

def board():
    copytree(PRIOR/'tf',BOARD,dirs_exist_ok=True)
    f=BOARD/'cart_nrom.sv'
    old=f.read_text()
    f.write_text(old[old.index('module cart_top('):old.index('wire [18:0] game148_chr_offset;')]+
                 (ROOT/'tests/nes-functional/fme1103.svh').read_text())
    def patch(name,*pairs):edit(BOARD/name,*pairs)
    patch('nes_probe.sv',("64'd4","64'd69"),("20'h1ffff","20'h3ffff"))
    # The switchable low window may also be PRG ROM. Exclude local work RAM.
    patch('rtl/nes.v',("mr_int && prg_addr[15] && prg_allow",
         "mr_int && (prg_addr[15] || (prg_addr[15:13]==3'd3 && !prg_linaddr[21])) && prg_allow"))
    for name in ('nes_source_epoch207.sv','nes_rom_loader.sv','nes_rom_boot.sv'):
        patch(name,("20'h40000","20'h60000"))
    patch('nes_rom_loader.sv',("loaded_bytes[17]?","(|loaded_bytes[19:17])?"),
          ("22'h200000+{5'd0,loaded_bytes[16:0]}","{4'h8,loaded_bytes[18],loaded_bytes[16:0]}"))
    patch('nes_rom_boot.sv',("check_address[17] ?","(|check_address[19:17]) ?"),
          ("(22'h200000 | check_address[16:0])","{4'h8,check_address[18],check_address[16:0]}"),
          ("(raw_check_address[21] ? 20'h20000 : 20'd0) | raw_check_address[16:0]",
           "{1'b0,raw_check_address[21] && raw_check_address[17],raw_check_address[21] && !raw_check_address[17],raw_check_address[16:0]}"))
    patch('nes_rom_service.sv',("22'h220000","22'h240000"))
    patch('nes_rom_spi.sv',("snapshot<={8'h89","snapshot<={8'h93"))

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    src=link/'src'
    anchor=" if(c->format==NES_20 && c->mapper==5 && !c->submapper && c->wiring==2 &&"
    edit(src/'nes_cartridge_header.h',(anchor,""" if(c->mapper==69 && !c->submapper && !c->wiring && !c->pattern_ram &&
    c->prg_size==131072 && c->chr_size==262144 &&
    (c->format==NES_20 ? c->work_ram==7 : c->work_ram<=1))return 0x93;
"""+anchor))
    edit(src/'nes_menu_diagnostic.c',(r'"n163\0";',r'"n163\0" "fme\0";'),('index>=23','index>=24'))
    edit(src/'nes_mmc479.h',('return index<23;', 'return index<24;'))
    for name in ('nes_menu_play.inc','nes_checkpoint_gpio.inc'):
        edit(src/name,('nes_board_id==0x81','nes_board_id==0x81 || nes_board_id==0x93'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=src/name
        f.write_text(f.read_text().replace('1102','1103'))
    for f in src.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
