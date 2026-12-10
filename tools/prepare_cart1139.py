"""MMC3 vertical reset with 64 KiB ROMs, plus battery support on the existing TF board."""
from play_cart1139 import *
from prepare_cart1129 import edit

TF=OUT.with_name('nes-cart1132')
def board():
    copytree(TF/'tf',OUT/'tf',dirs_exist_ok=True)
    b=OUT/'m4tv'
    copytree(TF/'tf',b,dirs_exist_ok=True)
    edit(b/'cart_nrom.sv',("21'h1ffff","21'h0ffff"),("22'h01ffff","22'h00ffff"))
    edit(b/'nes_probe.sv',("21'h01ffff","21'h00ffff"),("20'h1ffff","20'h0ffff"))
    edit(b/'nes_rom_service.sv',("25'h20000","25'h10000"),("22'h220000","22'h210000"))
    edit(b/'nes_source_epoch207.sv',("20'h40000","20'h20000"))
    edit(b/'nes_rom_boot.sv',("20'h20000","20'h10000"),("20'h40000","20'h20000"),
         ("check_address[17]","check_address[16]"),("check_address[16:0]","check_address[15:0]"))
    edit(b/'nes_rom_loader.sv',("20'h40000","20'h20000"),
         ("loaded_bytes[17]?","loaded_bytes[16]?"),("{5'd0,loaded_bytes[16:0]}","{6'd0,loaded_bytes[15:0]}"))

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    edit(s/'nes_cartridge_header.h',
         ('(!(c->wiring&1) || c->chr_size==262144)', '(!(c->wiring&1) || c->chr_size==262144 || c->prg_size==c->chr_size)'),
         ('if(c->prg_size==131072 && c->chr_size==131072)return 0x96;', '''if((c->wiring&1) && c->prg_size==c->chr_size &&
      (c->prg_size==65536 || c->prg_size==131072))return 0x89;
   if(c->prg_size==131072 && c->chr_size==131072)return 0x96;'''),
         ('if(c->mapper==4 && c->wiring==1 && c->chr_size==131072)return 0x89;',''))
    edit(s/'nes_savefile.c',('|| nes_board_id==0x8a) && id.rom_bytes==0x20000u',
         '|| nes_board_id==0x8a || nes_board_id==0x89) && id.rom_bytes==0x20000u'))
    edit(s/'nes_mmc479.h',('nes_board_id==0x89 ||','(nes_board_id==0x89 && !nes_cart_battery) ||'))
    edit(s/'nes_menu_diagnostic.c',('board="m4lv";','''board="m4lv";
    if(id==0x89 && nes_prg_bytes==65536)board="m4tv";'''))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_bytes(f.read_bytes().replace(b'debug1138',b'debug1139').replace(b'DEBUG1138',b'DEBUG1139').replace(b'edition=1138',b'edition=1139'))
    for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
