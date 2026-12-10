from play_cart1147 import OUT,PRIOR
from prepare_cart1129 import edit,copytree

def board():
    b=OUT/'ax256'
    copytree(OUT.with_name('nes-cart1129')/'uorb',b,dirs_exist_ok=True)
    edit(b/'nes_rom_spi.sv',("snapshot<={8'h9d","snapshot<={8'hb0"))
    edit(b/'nes_probe.sv',("17'h0c002","17'h08007"))
    edit(b/'cart_nrom.sv',
         ('// Four-bit UxROM latch. The upper 16 KiB always selects the last page.',
          '// AxROM. Preserve bit 4 in its physical position and ignore disconnected bit 3.'),
         ('page<=SaveStateBus_Din[3:0];','page<={SaveStateBus_Din[4],SaveStateBus_Din[2:0]};'),
         ('page<=prg_din[3:0];','page<={prg_din[4],prg_din[2:0]};'),
         ("{60'd0,page}","{59'd0,page[3],1'b0,page[2:0]}"),
         ("wire work_ram=prg_ain[15:13]==3'b011;",''),
         ("                work_ram ? (25'h3c0000 | prg_ain[12:0]) :",''),
         ("{7'd0,(prg_ain[14] ? 4'hf : page),prg_ain[13:0]}","{7'd0,page[2:0],prg_ain[14:0]}"),
         ('prg_allow=work_ram || ','prg_allow='),
         ('vram_a10=chr_ain_orig[10];','vram_a10=page[3];'),
         ("{11'h740,chr_ain_orig[10:0]}","{11'h740,vram_a10,chr_ain_orig[9:0]}"))

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    edit(s/'nes_cartridge_header.h',(' if(c->mapper==2 && c->wiring==3',""" if(c->mapper==7 && !c->diskdude && !c->wiring && !c->work_ram &&
    c->prg_size==262144 && !c->chr_size &&
    (c->format==NES_INES || (c->format==NES_20 && c->submapper<=2 && c->pattern_ram==7)))return 0xb0;
 if(c->mapper==2 && c->wiring==3"""))
    edit(s/'nes_menu_diagnostic.c',(r'"cd11\0";',r'"cd11\0" "ax256\0";'),('index>=52','index>=53'),
         ('if(id==0xa4 || id==0x9d)', 'if(id==0xa4 || id==0x9d || id==0xb0)'),
         ('(id==0x9d ? 0 :','(id!=0xa4 ? 0 :'))
    edit(s/'nes_mmc479.h',('return index<52;', 'return index<53;'),
         ('index==49 ||','index==49 || index==52 ||'),
         ('return (nes_board_id&0xfe)==0xae','return nes_board_id==0xb0 || (nes_board_id&0xfe)==0xae'),
         ('nes_board_id==0xa4 || nes_board_id==0x9d)', 'nes_board_id==0xa4 || nes_board_id==0x9d || nes_board_id==0xb0)'))
    if mode=='debug':
        edit(s/'nes_runtime_board165.inc',('NES_PATTERN_RAM && !(', 'NES_PATTERN_RAM && !(nes_board_id==0xb0 || '))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_bytes(f.read_bytes().replace(b'debug1146',b'debug1147').replace(b'DEBUG1146',b'DEBUG1147').replace(b'edition=1146',b'edition=1147'))
    for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
