"""Protect rendering BG fetches on both NROM bitplanes."""
from prepare_cart1125 import Path, OUT as PRIOR, ROOT, CARTS, GAMES, rom, copytree, edit

OUT=PRIOR.with_name('nes-cart1126')
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def board():
    b=OUT/'nr0'
    copytree(PRIOR/'nr0',b,dirs_exist_ok=True)
    protect_background(b)
    constrain_address(b)
    constrain_spi(b)
    constrain_config(b)

def constrain_config(b):
    with (b/'board.sdc').open('a') as f:
        f.write("set_max_delay 5.4 -from [get_registers {*|control|check_enable}] -to [get_registers {*|control|nr_config*}]\n")

def constrain_spi(b):
    # Keep all the checks on the original cycle, with extra routing margin
    # for the command checker and the two halves of the length comparator.
    with (b/'board.sdc').open('a') as f:
        f.write("set_max_delay 5.25 -from [get_registers {*|control|* *|loader|loaded_bytes*}] -to [get_registers {*|control|pending_header_error* *|control|raw_len_*_diff}]\n")

def constrain_address(b):
    # 17 * 5.952 ns less 74 ns leaves 27.184 ns for address plus capture.
    # Guide placement, then separately check the actual sum at all corners.
    with (b/'board.sdc').open('a') as f:
        f.write("\nset_max_delay 18.5 -from [all_registers] -to [get_ports {ROM_ADDR*}]\n")

def protect_background(b):
    edit(b/'rtl/ppu.sv',('output wire sprite_preview699,sprite_high703,',
        'output wire bg_pattern_read,sprite_preview699,sprite_high703,'),
        ('assign sprite_preview699=', """// No CPU PPUDATA access or sprite preview can use this window.
assign bg_pattern_read=is_rendering_d && !sprite_load_en &&
    read_2007_delayed==0 && write_2007_delayed==0;
assign sprite_preview699="""))
    edit(b/'rtl/nes.v',('wire sprite_wait,sprite_preview699;', 'wire sprite_wait,sprite_preview699,bg_pattern_read;'),
         ('sprite_preview699 && !cycle[0];','(sprite_preview699 || bg_pattern_read) && !cycle[0];'),
         ('.sprite_preview699(sprite_preview699),','.bg_pattern_read(bg_pattern_read),.sprite_preview699(sprite_preview699),'))

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=link/'src'/name
        f.write_bytes(f.read_bytes().replace(b'debug1125',b'debug1126').replace(b'DEBUG1125',b'DEBUG1126').replace(b'edition=1125',b'edition=1126'))
    (link/'src/nes_h1_stm32.c').touch()

if __name__=='__main__':
    board()

    for name in ('boko.trace','following/boko.trace','boko.png','following/boko.png'):
        dst=OUT/name
        dst.parent.mkdir(exist_ok=True)
        dst.write_bytes((PRIOR/name).read_bytes())
    for mode in ('debug','release'):arm(mode)
