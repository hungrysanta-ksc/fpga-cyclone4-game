"""VRC4e A2/A3 cartridge decoder. Same save layout as the VRC4d board."""
from play_cart1148 import OUT,PRIOR,CARTS
from prepare_cart1129 import edit,copytree
from prepare_cart1126 import constrain_address
from shutil import copyfile

def board(name):
    short=name=='v23s'
    b=OUT/name
    prior=OUT.with_name('nes-cart1118')
    copytree(prior/('vrc2a' if short else 'vrc4d'),b,dirs_exist_ok=True)
    edit(b/'nes_rom_spi.sv',("snapshot<={8'h"+('a1' if short else 'a2'),f"snapshot<={{8'h{CARTS[name][0]:02x}"))
    for f in ('nes_native_frame201.sv','nes_patch_capture181.sv','nes_native_raster181.sv','sink-program.hex'):
        if short or f=='sink-program.hex':copyfile(OUT.with_name('nes-cart1106')/'m4lc'/f,b/f)
    copyfile(prior/'vrc4d/cart_nrom.sv',b/'cart_nrom.sv')
    edit(b/'cart_nrom.sv',('MAPPER(25)','MAPPER(23)'),('MAPPER==22 || MAPPER==25','MAPPER==23'),
         ('a0=cpu[3], a1=cpu[2]','a0=cpu[2], a1=cpu[3]'))
    if short:
        edit(b/'cart_nrom.sv',("assign prg={2'd0,bank,","assign prg={3'd0,bank[3:0],"),
             ("assign chr={patterns[ppu[12:10]],","assign chr={1'b0,patterns[ppu[12:10]][6:0],"),
             ("assign predicted_chr={predicted,","assign predicted_chr={1'b0,predicted[6:0],"))
    else:
        # On a paused SAVE/LOAD the mapper byte lane can borrow the CPU's
        # read/modify/write port. Neither PPU translation port is multiplexed.
        edit(b/'cart_nrom.sv',
             ('.state_reg(SaveStateBus_Adr)', '.checkpoint(Savestate_MAPRAMactive),.state_reg(SaveStateBus_Adr)'),
             ('input wire state_write,','input wire checkpoint,state_write,'),
             ('wire [7:0] next_pattern=', """wire [7:0] shared_pattern=patterns[checkpoint ? state_lane : index];
   wire [7:0] next_pattern="""),
             ('patterns[index][3:0]','shared_pattern[3:0]'),
             ('patterns[index][7:4]','shared_pattern[7:4]'),
             (' : patterns[state_lane];',' : shared_pattern;'),
             ("prescaler<=prescaler<=3 ? prescaler+9'd338 : prescaler-9'd3;",
              "prescaler<=prescaler + ((prescaler<=3) ? 9'd338 : 9'd509);"))
    constrain_address(b)
    if short:
        # Tighten the loader counter paths without relaxing the 168 MHz clock.
        with (b/'board.sdc').open('a') as f:
            f.write("set_max_delay 5.3 -from [get_registers {*|diagnostic_release|release_reset* *|loader|*}] -to [get_registers {*|loader|remaining*}]\n")
    else:
        # Both byte-count carry and SPI edge-to-CRC stay single-cycle.
        with (b/'board.sdc').open('a') as f:
            f.write("set_max_delay 5.25 -from [get_registers {*|loader|loaded_bytes*}] -to [get_registers {*|loader|loaded_bytes* *|loader|count_complete}]\n")
            f.write("set_max_delay 5.4 -from [get_registers {*|control|sck_sync*}] -to [get_registers {*|control|crc*}]\n")

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    edit(s/'nes_cartridge_header.h',(' if(c->mapper==7 &&',""" if(c->mapper==23 && !c->wiring && !c->pattern_ram && !c->diskdude && c->prg_size==c->chr_size &&
    (c->format==NES_INES ? c->work_ram<=1 : (c->format==NES_20 && c->submapper==2 && (!c->work_ram || c->work_ram==7)))){
    if(c->prg_size==131072)return 0xb1;
    if(c->prg_size==262144)return 0xb2;
 }
 if(c->mapper==7 &&"""))
    edit(s/'nes_menu_diagnostic.c',(r'"ax256\0";',r'"ax256\0" "v23s\0" "v23l\0";'),('index>=53','index>=55'))
    edit(s/'nes_mmc479.h',('return index<53;', 'return index<55;'),
         ('return nes_board_id==0xb0','return nes_board_id==0xb1 || nes_board_id==0xb2 || nes_board_id==0xb0'))
    edit(s/'nes_planner211.c',('nes_board_id!=0xa2 &&','nes_board_id!=0xb1 && nes_board_id!=0xb2 && nes_board_id!=0xa2 &&'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_bytes(f.read_bytes().replace(b'debug1147',b'debug1148').replace(b'DEBUG1147',b'DEBUG1148').replace(b'edition=1147',b'edition=1148'))
    for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':
    for n in CARTS:board(n)
    for mode in ('debug','release'):arm(mode)
