"""Taito TC0190 and delayed IRQ variant with 128 KiB PRG and 256 KiB CHR."""
from play_cart1141 import *
from prepare_cart1129 import edit,copytree

TF=OUT.with_name('nes-cart1133')
def board():
    b=OUT/'t48x'
    (OUT/'following').mkdir(parents=True,exist_ok=True)
    for key in ('don','don2'):
        for ext in ('.trace','.png','-raw.trace','-compare.json','-writes.bin'):
            copyfile(PRIOR/(key+ext),OUT/(key+ext))
        for ext in ('.trace','.png'):
            copyfile(PRIOR/'following'/(key+ext),OUT/'following'/(key+ext))
    for name in ('don2-buffer.png','don2-dot.json','don2-writes.txt'):
        copyfile(PRIOR/name,OUT/name)
    copytree(PRIOR/'t48',OUT/'t48',dirs_exist_ok=True)
    copytree(PRIOR/'t48x',b,dirs_exist_ok=True)
    edit(b/'rtl/ppu.sv',
         ('output wire bg_pattern_read,','output wire ppudata_read,bg_pattern_read,'),
         ('assign bg_pattern_read=', '''// A CPU $2007 read in blanking is independent of the eight-dot rendering schedule.
assign ppudata_read=!is_rendering_d && vram_r_ppudata && !vram_w;
assign bg_pattern_read='''))
    edit(b/'rtl/nes.v',('wire sprite_wait,sprite_preview699,bg_pattern_read;', 'wire sprite_wait,sprite_preview699,bg_pattern_read,ppudata_read;'),
         ('(sprite_preview699 || bg_pattern_read) && !cycle[0];','(ppudata_read || ((sprite_preview699 || bg_pattern_read) && !cycle[0]));'),
         ('.bg_pattern_read(bg_pattern_read),','.ppudata_read(ppudata_read),.bg_pattern_read(bg_pattern_read),'))

    # During a BG-only stripe the OBJ left-edge bit has no visible effect.
    # Preserve the enabled-row setting in the streamed global clip field.
    edit(b/'nes_native_raster181.sv',
         ('display_mask[2:1]!=normal_mask[2:1]', '''display_mask[1]!=normal_mask[1] ||
       (display_mask[4] && display_mask[2]!=normal_mask[2])'''),
         ("1'b1,line_mask[2:1],1'b0", "1'b1,((palette_count==0 || line_mask[4]) ? line_mask[2] : normal_mask[2]),line_mask[1],1'b0"))

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_bytes(f.read_bytes().replace(b'debug1140',b'debug1141').replace(b'DEBUG1140',b'DEBUG1141').replace(b'edition=1140',b'edition=1141'))
    for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
