"""StarTropics message window. Preserve the MMC6 cartridge and save format."""
from shutil import copytree
from prepare_cart1107 import ROOT, OUT as PRIOR, CARTS, GAMES, rom, edit

OUT=PRIOR.with_name('nes-cart1108')
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def board():
    b=OUT/'hkrom'
    copytree(PRIOR/'hkrom',b,dirs_exist_ok=True)
    edit(b/'nes_native_raster181.sv',
        ('wire changed=palette_count==0 || line_palette!=held_palette || copy_gray!=line_mask[0];',
         """// A non-raw BG-off row already passed the complete backdrop check.
 // Only color zero is consumed. Keep the last materialized bank while
 // the game writes the next palette, then compare again when BG resumes.
 // Always establish the first bank, including a leading blank row.
 wire changed=palette_count==0 ||
              (line_mask[3] && (line_palette!=held_palette || copy_gray!=line_mask[0]));"""))

def arm():
    for mode in ('debug','release'):
        link=OUT/mode/'link'
        copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
        for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
            f=link/'src'/name
            f.write_text(f.read_text().replace('debug1107','debug1108'))
        for f in (link/'src').glob('nes_*.c'):f.touch()

if __name__=='__main__':
    board()
    arm()
