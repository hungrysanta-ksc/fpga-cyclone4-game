"""Taito TC0190 and delayed IRQ variant with 128 KiB PRG and 256 KiB CHR."""
from play_cart1140 import *
from prepare_cart1129 import edit,copytree

TF=OUT.with_name('nes-cart1133')
def board():
    copytree(TF/'t48',OUT/'t48',dirs_exist_ok=True)
    b=OUT/'t48x'
    copytree(TF/'t48',b,dirs_exist_ok=True)
    edit(b/'cart_nrom.sv',('128 KiB PRG and CHR','128 KiB PRG and 256 KiB CHR'),
         ('[5:0] c0,c1','[6:0] c0,c1'),('[6:0] c2,c3','[7:0] c2,c3'),
         ("banks={15'b0,horizontal","banks={9'b0,horizontal"),('SaveStateBus_Din[48:0]','SaveStateBus_Din[54:0]'),
         ('prg_din[6:0]','prg_din[7:0]'),('prg_din[5:0]','prg_din[6:0]'),
         ('[6:0] bank(input','[7:0] bank(input'),('[5:0] b0,b1,input [6:0] b2','[6:0] b0,b1,input [7:0] b2'),
         ('[6:0] hint=','[7:0] hint='),("{5'h10,hint,","{4'h8,hint,"),("{5'h10,bank(","{4'h8,bank("))
    edit(b/'nes_probe.sv',("20'h1ffff","20'h3ffff"))
    edit(b/'nes_rom_service.sv',("22'h220000","22'h240000"))
    edit(b/'rtl/nes.v',('(bg_pattern_read && !ppumem_addr[17])','bg_pattern_read'))
    edit(b/'nes_source_epoch207.sv',("20'h40000","20'h60000"))
    edit(b/'nes_rom_boot.sv',("20'h40000","20'h60000"),('check_address[17] ?', '(|check_address[19:17]) ?'),
         ("(22'h200000 | check_address[16:0])","{4'h8,check_address[18],check_address[16:0]}"),
         ("(raw_check_address[21] ? 20'h20000 : 20'd0) | raw_check_address[16:0]",
          "{1'b0,raw_check_address[21] && raw_check_address[17],raw_check_address[21] && !raw_check_address[17],raw_check_address[16:0]}"))
    edit(b/'nes_rom_loader.sv',("20'h40000","20'h60000"),
         ("loaded_bytes[17]?","(|loaded_bytes[19:17])?"),("22'h200000+{5'd0,loaded_bytes[16:0]}","{4'h8,loaded_bytes[18],loaded_bytes[16:0]}"))


def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    edit(s/'nes_cartridge_header.h',
         ('c->chr_size==131072 &&\n    !c->work_ram && !c->pattern_ram)return 0xa8;',
          '(c->chr_size==131072 || c->chr_size==262144) &&\n    !c->work_ram && !c->pattern_ram)return 0xa8;'))
    edit(s/'nes_menu_diagnostic.c',('board="m4tv";','''board="m4tv";
    if(id==0xa8 && nes_cart_bytes==0x60000u)board="t48x";'''))
    file,value=('nes_h1_stm32.c','expected_crc') if mode=='debug' else ('nes_retail_preload1054.inc','~crc')
    edit(s/file,(f'if({value}==0xe97c51a4u)',f'if({value}==0xe97c51a4u || {value}==0xb04ece9eu)'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_bytes(f.read_bytes().replace(b'debug1139',b'debug1140').replace(b'DEBUG1139',b'DEBUG1140').replace(b'edition=1139',b'edition=1140'))
    for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
