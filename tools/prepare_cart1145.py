from play_cart1145 import OUT,PRIOR,CARTS
from prepare_cart1129 import edit,copytree
def board():
    src=OUT.with_name('nes-cart1129')/'uorb'
    for name in CARTS:copytree(src,OUT/name,dirs_exist_ok=True)
    b=OUT/'ux512'
    edit(b/'cart_nrom.sv',('Four-bit','Five-bit'),('reg [3:0] page','reg [4:0] page'),
         ('SaveStateBus_Din[3:0]','SaveStateBus_Din[4:0]'),('prg_din[3:0]','prg_din[4:0]'),
         ("60'd0,page","59'd0,page"),("{7'd0,(prg_ain[14] ? 4'hf","{6'd0,(prg_ain[14] ? 5'h1f"))
    edit(b/'nes_probe.sv',("21'h03ffff","21'h07ffff"))
    edit(b/'nes_rom_loader.sv',("12'h3ff","12'h7ff"))
    for unit in ('nes_rom_loader','nes_rom_boot','nes_source_epoch207','nes_rom_service'):
        edit(b/(unit+'.sv'),("'h40000","'h80000"))
    edit(b/'nes_rom_spi.sv',("snapshot<={8'h9d","snapshot<={8'had"))
def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    edit(s/'nes_cartridge_header.h',(' if(c->mapper==2 && c->wiring==3',""" if(c->format==NES_20 && c->mapper==2 && c->submapper==2 && c->wiring==1 &&
    !c->chr_size && c->work_ram==7 && c->pattern_ram==7 &&
    (c->prg_size==262144 || c->prg_size==524288))return c->prg_size==262144 ? 0x9d : 0xad;
 if(c->mapper==2 && c->wiring==3"""))
    edit(s/'nes_menu_diagnostic.c',(r'"fcg\0";',r'"fcg\0" "ux512\0";'),('index>=49','index>=50'))
    edit(s/'nes_mmc479.h',('return index<49;', 'return index<50;'),('return nes_board_id==0xab','return nes_board_id==0xad || (nes_board_id==0x9d && !nes_cart_battery) || nes_board_id==0xab'),
         ('index==33 ||','index==33 || index==49 ||'))
    if mode=='debug':
        edit(s/'nes_runtime_board165.inc',('NES_PATTERN_RAM?0x7fffffffu:', 'NES_PATTERN_RAM && !(nes_board_id==0xad || (nes_board_id==0x9d && !nes_cart_battery))?0x7fffffffu:'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_bytes(f.read_bytes().replace(b'debug1144',b'debug1145').replace(b'DEBUG1144',b'DEBUG1145').replace(b'edition=1144',b'edition=1145'))
    for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
