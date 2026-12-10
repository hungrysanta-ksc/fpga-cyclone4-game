"""Protect rendering BG fetches on both mapper 12 CHR halves."""
from prepare_cart1119 import Path, OUT as PRIOR, ROOT, CARTS, GAMES, rom, copytree, edit

OUT=PRIOR.with_name('nes-cart1120')
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def board():
    b=OUT/'m12'
    copytree(PRIOR/'m12',b,dirs_exist_ok=True)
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
        f.write_bytes(f.read_bytes().replace(b'debug1119',b'debug1120').replace(b'DEBUG1105',b'DEBUG1120').replace(b'edition=1105',b'edition=1120'))
    (link/'src/nes_h1_stm32.c').touch()

if __name__=='__main__':
    board()
    # Reuse the exact first-room reference, without modifying the prior run.
    for name in ('deja.trace','deja-raw.trace','following/deja.trace','following/deja-raw.trace','deja.png','following/deja.png'):
        dst=OUT/name
        dst.parent.mkdir(exist_ok=True)
        dst.write_bytes((PRIOR/name).read_bytes())
    for m in ('debug','release'):arm(m)
