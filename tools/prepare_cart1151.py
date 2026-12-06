"""512 KiB MMC5 with 8 KiB CHR RAM, 1 KiB ExRAM and 8 KiB PRG NVRAM."""
from play_cart1151 import OUT,PRIOR
from prepare_cart1129 import edit,copytree

def board():
    b=OUT/'m5s'
    copytree(PRIOR.with_name('nes-cart1136')/'m5',b,dirs_exist_ok=True)
    edit(b/'cart_nrom.sv',('selected[6:0],cpu[12:0]',"1'b0,selected[5:0],cpu[12:0]"))
    edit(b/'nes_probe.sv',("21'h0fffff","21'h07ffff"))
    edit(b/'nes_rom_spi.sv',("snapshot<={8'h84","snapshot<={8'hb5"))
    edit(b/'nes_rom_loader.sv',("21'h100000","21'h080000"),("loaded_bytes[19:8]==12'hfff","loaded_bytes[19:8]==12'h7ff"))
    edit(b/'nes_rom_boot.sv',("21'h100000","21'h080000"))
    edit(b/'nes_rom_service.sv',("25'h100000","25'h080000"))

    # A19 of the CPU ROM address is tied low on a 512 KiB image. Only
    # retire the removed source pair; keep the SPI checker and all A0..18.
    f=b/'cdc576.sdc'
    lines=f.read_bytes().splitlines(keepends=True)
    absent=[l for l in lines if b'|address_hold[19]' in l and b'|check_response_address[19]' in l]
    assert len(absent)==2
    f.write_bytes(b''.join(l for l in lines if l not in absent))

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    anchor='   if(c->mapper==5 && c->prg_size==1048576) return 0x84;'
    edit(s/'nes_cartridge_header.h',(anchor,anchor+'\n   if(c->mapper==5 && c->prg_size==524288) return 0xb5;'))
    edit(s/'nes_menu_diagnostic.c',(r'"vrc7b\0";',r'"vrc7b\0" "m5s\0";'),('index>=57','index>=58'))
    edit(s/'nes_mmc479.h',('return index<57;', 'return index<58;'),
         ('return (index&~1u)==40','return index==57 || (index&~1u)==40'))
    edit(s/'nes_savefile.c',('return (nes_board_id==0x9c || bytes>=','return (nes_board_id==0xb5 || nes_board_id==0x9c || bytes>='))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_bytes(f.read_bytes().replace(b'debug1150',b'debug1151').replace(b'DEBUG1150',b'DEBUG1151').replace(b'edition=1150',b'edition=1151'))
    for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
