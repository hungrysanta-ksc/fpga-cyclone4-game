"""Enable the verified blank-row convention of the shared N163 collector."""
from shutil import copytree
from prepare_jump1098 import edit
from test_namco1100 import PRIOR, OUT

def generate(mode):
    link=OUT/mode/"link"
    copytree(PRIOR/mode/"link",link,dirs_exist_ok=True)
    src=link/"src"
    # Only N163 gains the collector capability. Preserve all checks on the
    # source group, palette epoch, patches and reserved bits.
    edit(src/"nes_planner211.c",
         ("nes_board_id!=0x90)||(s->rows[y]>>3)",
          "nes_board_id!=0x90 && nes_board_id!=0x92)||(s->rows[y]>>3)"))
    if mode=="debug":
        for name in ("nes_menu_diagnostic.c","nes_checkpoint112.c"):
            edit(src/name,("debug1099","debug1100"))
        edit(src/"nes_checkpoint112.c",("DEBUG1099","DEBUG1100"))
        edit(src/"nes_budget210.c",("edition=1099","edition=1100"))
    for f in src.glob("nes_*.c"):f.touch()

if __name__=="__main__":
    for mode in ("debug","release"):generate(mode)
