"""Use bounded BG pattern holds on the 128 KiB TFROM board."""
from play_cart1131 import OUT as PRIOR,BASE,GAMES,CARTS,rom,ROOT,Path
from shutil import copytree,copyfile
from prepare_nes_kirby1023 import edit

OUT=PRIOR.with_name('nes-cart1132')
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def board():
    board=OUT/'tf'
    copytree(PRIOR/'tf',board,dirs_exist_ok=True)
    for key in ('intro','avengers'):
        for ext in ('png','trace'):
            name=key+'.'+ext
            copyfile(PRIOR/name,OUT/name)
    copytree(PRIOR/'following',OUT/'following',dirs_exist_ok=True)
    copyfile(PRIOR/'masks.txt',OUT/'masks.txt')

    edit(board, 'rtl/ppu.sv',
         ('output wire sprite_preview699,sprite_high703,',
          'output wire bg_pattern_read,sprite_preview699,sprite_high703,'),
         ('assign sprite_preview699=',
          '''// A rendering pattern read can hold its address across pre-CE master
// clocks. CPU PPUDATA overlaps and sprite mapper previews remain separate.
assign bg_pattern_read=is_rendering_d && !sprite_load_en &&
    read_2007_delayed==0 && write_2007_delayed==0;
assign sprite_preview699='''))
    edit(board, 'rtl/nes.v',
         ('wire sprite_wait,sprite_preview699;', 'wire sprite_wait,sprite_preview699,bg_pattern_read;'),
         ('sprite_preview699 && !cycle[0];',
          '(sprite_preview699 || (bg_pattern_read && !ppumem_addr[17])) && !cycle[0];'),
         ('.sprite_preview699(sprite_preview699),',
          '.bg_pattern_read(bg_pattern_read),.sprite_preview699(sprite_preview699),'))

    # TFROM admits only 17-bit offsets for each ROM. Keep the full
    # physical reply check, ROM range checks and CPU/PPU selector.
    edit(board,'nes_rom_service.sv',
         ('reg [15:0] cpu_line_tag','reg [13:0] cpu_line_tag'),
         ('cpumem_addr[18:3]', 'cpumem_addr[16:3]'),
         ('pending_address[18:3]', 'pending_address[16:3]'))

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=link/'src'/name
        f.write_bytes(f.read_bytes().replace(b'debug1131',b'debug1132').replace(b'DEBUG1131',b'DEBUG1132').replace(b'edition=1131',b'edition=1132'))
    (link/'src/nes_h1_stm32.c').touch()

if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
