"""Share independent clipping and verified backdrop rows on the two large CHR profiles."""
from shutil import copytree,copyfile
from prepare_cart1105 import OUT as PRIOR,ROOT,edit
from play_cart1105 import GAMES,rom,CARTS as ALL
from build_ff3_menu_client import overlay
from test_cart1102 import seed,run
from functools import partial

OUT=PRIOR.with_name('nes-cart1106')
CARTS={n:v for n,v in ALL.items() if v[2]==18}
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)
scene=partial(seed,OUT=OUT)
TB=OUT.parent/'nes-cart1092/tb'

def board(name):
    b=OUT/name
    copytree(PRIOR/name,b,dirs_exist_ok=True)
    img=bytearray.fromhex((TB/'sink-program.hex').read_text())
    code,labels=overlay(turbo=True,shoulders=True,settle=True)
    assert len(code)<=0x640 and img[0x1a40:0x1a44]==bytes.fromhex('48 29 f9 ff')
    img[0x1400:0x1400+len(code)]=code
    (b/'sink-program.hex').write_text(img.hex('\n')+'\n',newline='\n')
    for f in ('nes_native_raster181.sv','nes_patch_capture181.sv'):
        copyfile(TB/f,b/f)
    # Keep the MMC3 tile identity, CHR ROM path and STOP ownership.
    assert (TB/'nes_native_compact181.sv').read_bytes()==(b/'nes_native_compact181.sv').read_bytes()
    edit(b/'nes_native_frame201.sv',
      (' nes_patch_capture181 pixels(',''' wire non_backdrop,blank_no_fetch;
 wire [5:0] real_groups;
 assign group_count=real_groups==0 ? 6'd1 : real_groups;
 nes_patch_capture181 pixels(
  .backdrop(palette[5:0]),.non_backdrop(non_backdrop),'''),
      (".blank_no_fetch(1'b0)",".blank_no_fetch(blank_no_fetch)"),
      ('.exception_count(exception_count),.group_count(group_count)', '.exception_count(exception_count),.group_count(real_groups)'),
      (' nes_native_raster181 raster(',''' nes_native_raster181 raster(
  .non_backdrop(non_backdrop),.blank_no_fetch(blank_no_fetch),'''))

    if name=='m4sc':opening_rows(b)

def opening_rows(b):
    # A CHR switch within the first tile band can strand several single-line
    # groups. Keep the actual pixels of a split instead. previous_valid goes
    # low after raw, bounding additional raw rows to four in the first band.
    edit(b/'nes_native_compact181.sv',
         ('assign row_needs_patch=row_bad || (column!=33 && !empty_row);',
          '''wire split_first_band=row_count<8 && previous_valid && different && row_fine!=0;
 assign row_needs_patch=row_bad || (column!=33 && !empty_row) || split_first_band;'''))

def arm():
    for mode in ('debug','release'):
        link=OUT/mode/'link'
        copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
        # Both cartridge variants now have the 256-pixel backdrop proof and group fallback.
        edit(link/'src/nes_planner211.c',
             ('nes_board_id!=0x92)', 'nes_board_id!=0x92 && nes_board_id!=0x97 && nes_board_id!=0x98)'))
        for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
            f=link/'src'/name
            f.write_text(f.read_text().replace('debug1105','debug1106'))
        for f in (link/'src').glob('nes_*.c'):f.touch()
if __name__=='__main__':
    for n in CARTS:board(n)
    for k in GAMES:copyfile(PRIOR/(k+'.trace'),OUT/(k+'.trace'))
    arm()
