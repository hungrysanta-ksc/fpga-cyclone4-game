"""Leave normal retail untouched. Give the MMC5 battle repro three minutes."""
from shutil import copytree
from prepare_exrom1097 import BASE, OUT, edit

def generate(mode):
    link=OUT/mode/"link"
    copytree(BASE.parent/mode/"link",link,dirs_exist_ok=True)
    src=link/"src"
    if mode=="debug":
        for name in ("nes_menu_diagnostic.c","nes_checkpoint112.c"):
            edit(src/name,("debug1096","debug1097"))
        edit(src/"nes_checkpoint112.c",("DEBUG1096","DEBUG1097"))
        edit(src/"nes_budget210.c",("edition=1096","edition=1097"))
        edit(src/"nes_runtime_board165.inc",("NES_PATTERN_RAM?0x7fffffffu:6000,",
             "NES_PATTERN_RAM?0x7fffffffu:(nes_board_id==0x90?18000:6000),"))
    for f in src.glob("nes_*.c"):f.touch()

if __name__=="__main__":
    for mode in ("debug","release"):generate(mode)
