"""Use complete row identity for MMC5 stairway splits, as on VRC6a."""
from shutil import copytree
from prepare_cart1113 import OUT as PRIOR, ROOT, CARTS, GAMES, rom, edit

OUT=PRIOR.with_name('nes-cart1114')
BOARD=OUT/'ex5s'
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def board():
    copytree(PRIOR/'ex5s',BOARD,dirs_exist_ok=True)
    edit(BOARD/'nes_native_compact181.sv',
         ('input wire blank_no_fetch,','input wire checked_uniform_split,blank_no_fetch,'),
         (' assign row_needs_patch=row_bad ||',''' // Only a fully captured backdrop split may use a spare raw slot.
 wire pixel_split=checked_uniform_split && previous_valid && different && row_fine!=0 && column==33;
 assign row_needs_patch=pixel_split || row_bad ||'''),
         ("different || !previous_valid || row_fine==0 || row_fine!=last_fine+3'd1","different || !previous_valid"),
         ('row_fine,last_fine;','row_fine;'),('last_fine<=0;',''),('last_fine<=row_fine;',''))
    edit(BOARD/'nes_native_frame201.sv',
         (' nes_native_compact181 compact(',''' nes_native_compact181 compact(
  .checked_uniform_split(!non_backdrop && patch_count<7),'''))

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    src=link/'src'
    edit(src/'nes_planner211.c',('nes_board_id==0x8d && prior_fine<8',
         '(nes_board_id==0x8d || nes_board_id==0x9c) && prior_fine<8'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=src/name
        f.write_text(f.read_text().replace('debug1113','debug1114'))
    for f in src.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
