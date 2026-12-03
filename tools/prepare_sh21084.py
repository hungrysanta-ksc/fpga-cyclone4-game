"""Extend the SH2 core's bounded pre-sample wait to rendering BG pattern reads."""
from shutil import copytree
from prepare_nes_kirby1023 import edit
from prepare_sh21083 import OUT as BASE

OUT = BASE.with_name('nes-fire1084')


def prepare():
    board = OUT / 'board'
    copytree(BASE / 'board', board, dirs_exist_ok=True)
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
    link = OUT / 'debug/link'
    copytree(BASE / 'debug/link', link, dirs_exist_ok=True)
    src = link / 'src'
    for name in ('nes_checkpoint112.c','nes_menu_diagnostic.c'):
        edit(src, name, ('debug1083','debug1084'))
    edit(src, 'nes_checkpoint112.c', ('DEBUG1083','DEBUG1084'))
    edit(src, 'nes_budget210.c', ('edition=1083','edition=1084'))
    (src / 'nes_h1_stm32.c').touch()


if __name__=='__main__':
    prepare()
