"""Keep a single ID and image for the 128+128 and 256+256 KiB N163 layouts."""
from shutil import copytree
from probe_namco1099 import OUT,PRIOR
from prepare_jump1098 import edit

def generate(mode):
    link=OUT/mode/"link"
    copytree(PRIOR/mode/"link",link,dirs_exist_ok=True)
    src=link/"src"
    edit(src/"nes_cartridge_header.h",(" // Legacy byte 8",""" if(c->mapper==19 && !c->submapper && c->prg_size==c->chr_size &&
    (c->prg_size==131072 || c->prg_size==262144) && !c->pattern_ram &&
    (c->format==NES_INES ? c->work_ram<=1 :
      c->work_ram==((c->wiring&2)?0x70:0x07)))return 0x92;
 // Legacy byte 8"""))
    edit(src/"nes_menu_diagnostic.c",('"ex5r\\0";','"ex5r\\0" "n163\\0";'),("if(index>=22)","if(index>=23)"))
    edit(src/"nes_mmc479.h",("index<22 && ((0x3f5fdeu","index<23 && ((0x7f5fdeu"),
        ("(nes_board_id==0x90 && nes_prg_bytes==0x80000u)?4u:0u",
         "((nes_board_id==0x90 && nes_prg_bytes==0x80000u)||(nes_board_id==0x92 && nes_prg_bytes==0x20000u))?4u:0u"))
    edit(src/"nes_savefile.c",("    if(nes_board_id==0x91)return","    if(nes_board_id==0x92)return 1649u*8;\n    if(nes_board_id==0x91)return"))
    if mode=="debug":
        for name in ("nes_menu_diagnostic.c","nes_checkpoint112.c"):
            edit(src/name,("debug1098","debug1099"))
        edit(src/"nes_checkpoint112.c",("DEBUG1098","DEBUG1099"))
        edit(src/"nes_budget210.c",("edition=1098","edition=1099"))
    for f in src.glob("nes_*.c"):f.touch()

if __name__=="__main__":
    for mode in ("debug","release"):generate(mode)
