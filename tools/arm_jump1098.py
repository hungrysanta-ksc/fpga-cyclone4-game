"""Select MMC5 CHR RAM by NES 2.0 geometry. Keep other cartridge IDs stable."""
from shutil import copytree
from prepare_jump1098 import OUT,PRIOR,edit

def generate(mode):
    link=OUT/mode/"link"
    copytree(PRIOR/mode/"link",link,dirs_exist_ok=True)
    src=link/"src"
    edit(src/"nes_cartridge_header.h",(" // Legacy byte 8", """ if(c->format==NES_20 && c->mapper==5 && !c->submapper && c->wiring==2 &&
    c->prg_size==1048576 && !c->chr_size && c->work_ram==0x70 && c->pattern_ram==9)return 0x91;
 // Legacy byte 8"""))
    edit(src/"nes_menu_diagnostic.c",('"ex5w\\0";','"ex5w\\0" "ex5r\\0";'),("if(index>=21)","if(index>=22)"))
    edit(src/"nes_mmc479.h",("index<21 && ((0x1f5fdeu","index<22 && ((0x3f5fdeu"),
         ("index<20 && ((0xc5f52u","index<22 && ((0x2c5f52u"))
    edit(src/"nes_savefile.c",("    if(nes_board_id==0x87)return","    if(nes_board_id==0x91)return 5857u*8;\n    if(nes_board_id==0x87)return"))
    edit(src/"nes_checkpoint_gpio.inc",("if((nes_board_id==0x80 ||","if((nes_board_id==0x91 || nes_board_id==0x80 ||"))
    if mode=="debug":
        for name in ("nes_menu_diagnostic.c","nes_checkpoint112.c"):
            edit(src/name,("debug1097","debug1098"))
        edit(src/"nes_checkpoint112.c",("DEBUG1097","DEBUG1098"))
        edit(src/"nes_budget210.c",("edition=1097","edition=1098"))
    for f in src.glob("nes_*.c"):f.touch()

if __name__=="__main__":
    for mode in ("debug","release"):generate(mode)
