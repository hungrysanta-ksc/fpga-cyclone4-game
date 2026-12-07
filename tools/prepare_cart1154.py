"""512+512 KiB MMC5, battery-backed 8 KiB WRAM and extended attributes."""
from play_cart1154 import OUT,PRIOR,CARTS,GAMES,rom,ROOT
from prepare_cart1129 import copytree,edit
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)
BOARD=OUT/'m5z'

def board():
    b=BOARD
    copytree(OUT.with_name('nes-cart1114')/'ex5s',b,dirs_exist_ok=True)
    edit(b/'nes_rom_spi.sv',("8'h9c,flags","8'hb7,flags"))
    edit(b/'nes_rom_loader.sv',("22'h060000","22'h100000"),("pattern=loaded_bytes[18]","pattern=loaded_bytes[19]"),
         ("{pattern,3'b000,loaded_bytes[17:0]}","{pattern,2'b00,loaded_bytes[18:0]}"),("13'h05ff","13'h0fff"))
    edit(b/'nes_rom_boot.sv',("22'h060000","22'h100000"),("pattern=check_address[18]","pattern=check_address[19]"),
         ("{pattern,3'b000,check_address[17:0]}","{pattern,2'b00,check_address[18:0]}"),
         ("{raw_check_address[20:18],raw_check_address[21],raw_check_address[17:0]}",
          "{raw_check_address[20:19],raw_check_address[21],raw_check_address[18:0]}"))
    edit(b/'nes_source_epoch207.sv',("22'h060000","22'h100000"))
    edit(b/'nes_probe.sv',("21'h0fffff","21'h07ffff"),("20'h3ffff","20'h7ffff"))
    edit(b/'cart_nrom.sv',("work_ram ? 25'h3fffff :","work_ram ? {12'h1e0,prg_ain[12:0]} :"),
         ("{7'd0,prg[17:0]}","{6'd0,prg[18:0]}"),
         ("assign prg_allow=prg_ain<16'h2000 ||","assign prg_allow=prg_ain<16'h2000 || (work_ram && (!prg_write || ram_writable)) ||"),
         ("22'h200000 | chr[16:0]","22'h200000 | chr[18:0]"),
         ("22'h200000 | prediction[16:0]","22'h200000 | prediction[18:0]"))

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    anchor=' if(c->format==NES_20 && c->mapper==5 && !c->submapper && c->wiring==1 &&'
    edit(s/'nes_cartridge_header.h',(anchor,""" if(c->format==NES_20 && c->mapper==5 && !c->submapper && c->wiring==2 &&
    c->prg_size==524288 && c->chr_size==524288 && c->work_ram==0x70 && !c->pattern_ram)return 0xb7;
"""+anchor))
    edit(s/'nes_menu_diagnostic.c',(r'"m5d\0";',r'"m5d\0" "m5z\0";'),('index>=59','index>=60'))
    edit(s/'nes_mmc479.h',('return index<59;', 'return index<60;'))
    edit(s/'nes_native165.c',('bool wide=nes_board_id==0x90','bool wide=nes_board_id==0xb7 || nes_board_id==0x90'))
    edit(s/'nes_planner211.c',('nes_board_id!=0x90 &&','nes_board_id!=0xb7 && nes_board_id!=0x90 &&'))
    if mode=='debug':
        edit(s/'nes_runtime_board165.inc',('nes_board_id==0x90 || nes_board_id==0x9c','nes_board_id==0xb7 || nes_board_id==0x90 || nes_board_id==0x9c'))
    for f in s.glob('nes_*.c'):
        f.write_bytes(f.read_bytes().replace(b'debug1153',b'debug1154').replace(b'DEBUG1153',b'DEBUG1154').replace(b'edition=1153',b'edition=1154'))
        f.touch()
if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
