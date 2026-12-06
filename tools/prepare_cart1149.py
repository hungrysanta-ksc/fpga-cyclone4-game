"""VRC4b for 128 KiB PRG and 128 KiB CHR. Preserve the existing VRC4d route."""
from play_cart1149 import OUT,PRIOR,CARTS
from prepare_cart1129 import edit,copytree

def board():
    b=OUT/'vrc4b'
    copytree(PRIOR/'v23s',b,dirs_exist_ok=True)
    edit(b/'nes_rom_spi.sv',("snapshot<={8'hb1","snapshot<={8'hb3"))
    edit(b/'cart_nrom.sv',('MAPPER(23)','MAPPER(25)'),('MAPPER==23','MAPPER==25'),
         ('a0=cpu[2], a1=cpu[3]','a0=cpu[1], a1=cpu[0]'))

    # A clipped playfield can share the same clip mask with an unclipped
    # BG-only status strip iff the eight settled edge pixels are all backdrop.
    # BG-off lines still need all 256 samples. A mid-line change forces raw.
    edit(b/'nes_patch_capture181.sv',('output reg non_backdrop,','input wire bg_on,output reg non_backdrop,'),
         ('pixel_valid && color!=backdrop','pixel_valid && (!bg_on || dot<10) && color!=backdrop'))
    edit(b/'nes_native_frame201.sv',('.backdrop(palette[5:0]),','.backdrop(palette[5:0]),.bg_on(display_mask[3]),'))
    edit(b/'nes_native_raster181.sv',
         ('assign row_needs_patch=row_bad || (!line_mask[3] && non_backdrop);', '''wire align_left=palette_count!=0 && normal_mask[3] && !normal_mask[1] && line_mask[4:3]==2'b01;
 assign row_needs_patch=row_bad || ((!line_mask[3] || (align_left && line_mask[1])) && non_backdrop);'''),
         ('display_mask[2:1]!=normal_mask[2:1]', 'display_mask[2:1]!=normal_mask[2:1] && (display_mask[4] || normal_mask[1])'),
         ("(line_mask[3] ? line_mask[2:1] : 2'b00)","(align_left ? normal_mask[2:1] : (line_mask[3] ? line_mask[2:1] : 2'b00))"))

    # Tighter routing goals for the two 168 MHz loader paths. No extra cycles.
    with (b/'board.sdc').open('a') as f:
        f.write("set_max_delay 5.20 -from [get_registers {*|control|check_next*}] -to [get_registers {*|reader|check_response_address*}]\n")
        f.write("set_max_delay 5.35 -from [get_registers {*|control|load_end}] -to [get_registers {*|loader|reject_state*}]\n")

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    # Remove the two redundant copies of the 1148 test inside the format branches.
    f=s/'nes_cartridge_header.h'
    src=f.read_text()
    start=src.index(' if(c->mapper==23 &&')
    rule=src[start:src.index(' if(c->mapper==7 &&',start)]
    assert src.count(rule)==3
    f.write_bytes((src[:start]+rule+src[start:].replace(rule,'')).encode())
    anchor='  if(c->mapper==25 && c->prg_size==262144'
    edit(f,(anchor,"""  if(c->mapper==25 && c->prg_size==131072 && c->chr_size==131072 &&
     (c->format==NES_INES ? c->work_ram<=1 :
       (c->format==NES_20 && c->submapper==1 && (c->work_ram==0 || c->work_ram==7))))return 0xb3;
"""+anchor))
    edit(s/'nes_menu_diagnostic.c',(r'"v23l\0";',r'"v23l\0" "vrc4b\0";'),('index>=55','index>=56'))
    edit(s/'nes_mmc479.h',('return index<55;', 'return index<56;'),
         ('return nes_board_id==0xb1','return nes_board_id==0xb3 || nes_board_id==0xb1'))
    edit(s/'nes_planner211.c',('nes_board_id!=0xb1 &&','nes_board_id!=0xb3 && nes_board_id!=0xb1 &&'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_bytes(f.read_bytes().replace(b'debug1148',b'debug1149').replace(b'DEBUG1148',b'DEBUG1149').replace(b'edition=1148',b'edition=1149'))
    for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
