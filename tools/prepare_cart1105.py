"""Horizontal MMC3. Share one fitted image per PRG/CHR geometry across RAM policies."""
from shutil import copytree,copyfile
from prepare_cart1104 import ROOT,BASE,edit
from play_cart1105 import CARTS,OUT,PRIOR

def board(name):
    ident,p,c,_=CARTS[name]
    target=OUT/name
    # Reuse the checked paired-plane loader for each physical address split.
    src={ (17,17):BASE/'tf',(17,18):PRIOR.with_name('nes-cart1103')/'fme',
          (18,18):PRIOR/'m4b'}[p,c]
    copytree(src,target,dirs_exist_ok=True)
    for f in ('cart_nrom.sv','rtl/nes.v','nes_probe.sv'):
        copyfile(PRIOR/'m4b'/f,target/f)
    if p==17:
        edit(target/'cart_nrom.sv',("21'h3ffff","21'h1ffff"))
        edit(target/'nes_probe.sv',("21'h03ffff","21'h01ffff"))
    if name=='m4sc':
        # Use the same bounded, pre-CE wait on all outstanding CHR reads.
        # The ROM reader and independent data/identity check keep running.
        edit(target/'rtl/nes.v',("ppumem_addr[21:18]==4'h8 &&\n   sprite_preview699 && !cycle[0];",
                                 "ppumem_addr[21:18]==4'h8;"))
    if name=='m4sh':
        # Given count_update, only BEGIN can preload total and only RELEASE
        # can advance. Remove redundant one-hot state decodes on counter data.
        edit(target/'nes_rom_loader.sv',
             ('!active_reset && phase[RELEASE] && !stop;', '!active_reset && !accepted_load_begin && !stop;'),
             ('count_begin && load_chr32 && !active_reset','accepted_load_begin && load_chr32 && !active_reset && !stop'),
             ("loaded_bytes[19]<=loaded_bytes[19] ^ (&loaded_bytes[18:0]);","loaded_bytes[19]<=1'b0;"))
    if c==18:
        edit(target/'cart_nrom.sv',("22'h01ffff","22'h03ffff"))
        edit(target/'nes_probe.sv',("20'h1ffff","20'h3ffff"))
    if p==18:
        # Chip 'n Dale 2 enables rendering at reset before its first OAM fill.
        edit(target/'rtl/ppu.sv',('.power_up_uninitialized("TRUE")','.power_up_uninitialized("FALSE")'))
        for f in ('nes_rom_loader.sv','nes_rom_boot.sv','nes_source_epoch207.sv'):
            edit(target/f,("20'h60000","20'h80000"))
        edit(target/'nes_rom_loader.sv',("{5'd0,loaded_bytes[16:0]}","{4'd0,loaded_bytes[17:0]}"))
        edit(target/'nes_rom_boot.sv',("check_address[16:0]","check_address[17:0]"))
        edit(target/'nes_rom_service.sv',("22'h220000","22'h240000"))
    old={'tf':'89','fme':'93','m4b':'95'}[src.name]
    edit(target/'nes_rom_spi.sv',("snapshot<={8'h"+old,"snapshot<={8'h"+f'{ident:02x}'))

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    src=link/'src'
    anchor=' if(c->mapper==69 &&'
    edit(src/'nes_cartridge_header.h',(anchor,""" if(c->mapper==4 && !c->submapper && !(c->wiring&~2u) && !c->pattern_ram &&
    (c->format==NES_INES ? c->work_ram<=1 :
      (c->wiring ? c->work_ram==0x70 : (c->work_ram==0 || c->work_ram==7)))){
  if(c->prg_size==131072 && c->chr_size==131072)return 0x96;
  if(c->prg_size==131072 && c->chr_size==262144)return 0x97;
  if(c->prg_size==262144 && c->chr_size==262144)return 0x98;
 }
"""+anchor))
    edit(src/'nes_menu_diagnostic.c',(r'"m4b\0";',r'"m4b\0" "m4sh\0" "m4sc\0" "m4lc\0";'),
         ('index>=26','index>=29'),('uint8_t nes_board_id;','uint8_t nes_board_id,nes_cart_battery;'),
         ('nes_cart_bytes=f_size(&file)-16u;','nes_cart_battery=header[6]&2u;\n   nes_cart_bytes=f_size(&file)-16u;'))
    edit(src/'nes_mmc479.h',('return index<26;', 'return index<29;'),
         ('extern uint8_t nes_board_id;',"""extern uint8_t nes_board_id,nes_cart_battery;
static inline int nes_no_battery(void){
 return nes_board_id==0x7f || nes_board_id==0x82 || nes_board_id==0x8d ||
        nes_board_id==0x89 || nes_board_id==0x8b || nes_board_id==0x81 ||
        nes_board_id==0x93 || nes_board_id==0x94 ||
        (nes_board_id>=0x96 && nes_board_id<=0x98 && !nes_cart_battery);
}"""))
    for name in ('nes_menu_play.inc','nes_checkpoint_gpio.inc'):
        edit(src/name,('nes_board_id==0x7f || nes_board_id==0x82 || nes_board_id==0x8d || nes_board_id==0x89 || nes_board_id==0x8b || nes_board_id==0x81 || nes_board_id==0x93 || nes_board_id==0x94','nes_no_battery()'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=src/name
        f.write_text(f.read_text().replace('1104','1105'))
    for f in src.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    for name in CARTS:board(name)
    for mode in ('debug','release'):arm(mode)
