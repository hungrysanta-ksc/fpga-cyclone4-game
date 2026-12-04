"""Translate an imminent SH2 high-plane fetch using its post-trigger CHR page."""
from shutil import copytree
import argparse

from prepare_nes_kirby1023 import edit
from prepare_sh21082 import OUT as BASE

OUT = BASE.with_name('nes-fire1083')


def board():
    dest=OUT/'board'
    copytree(BASE/'board',dest,dirs_exist_ok=True)
    edit(dest, 'cart_nrom.sv',
         ('''wire [2:0] hint_reg = game148_hint_logic[12] ? (sh2_latch[1] ? 3'd4 : 3'd2)
                                             : {2'b00,sh2_latch[0]};''',
          '''// A real FD low-plane read selects the FD bank for the next plane.
// Translate only the speculative address here. The live read and mapper
// latch still switch at the original access-end edge.
wire hint_after_fd=!chr_ain[13] && chr_ain[11:3]==9'h1fa &&
                   chr_ain[12]==game148_hint_logic[12] && game148_hint_logic[3];
wire hint_fe=sh2_latch[game148_hint_logic[12]] && !hint_after_fd;
wire [2:0] hint_reg=game148_hint_logic[12] ? (hint_fe ? 3'd4 : 3'd2) : {2'b00,hint_fe};'''),
         ('''prg_din : (game148_hint_logic[12] ? high_page : low_page);''',
          '''prg_din : (game148_hint_logic[12] ? (hint_fe ? chr_bank_4 : chr_bank_2)
                                                        : (hint_fe ? chr_bank_1 : chr_bank_0));'''))
    return dest


def debug_link():
    dest=OUT/'debug/link'
    copytree(BASE/'debug/link', dest, dirs_exist_ok=True)
    src=dest/'src'
    for name in ('nes_checkpoint112.c','nes_menu_diagnostic.c'):
        edit(src,name,('debug1082','debug1083'))
    edit(src,'nes_checkpoint112.c',('DEBUG1082','DEBUG1083'))
    edit(src,'nes_budget210.c',('edition=1082','edition=1083'))
    (src/'nes_h1_stm32.c').touch()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--debug-link',action='store_true')
    if parser.parse_args().debug_link:
        debug_link()
    else:
        board()
