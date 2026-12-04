"""Prepare the paired ARM images from the 1065 source, retaining their fitted boards."""
from pathlib import Path
from shutil import copytree
from prepare_sxrom1065 import ROOT, OUT as BASE

OUT=BASE.parent/"nes-ff12-1066"

def prepare(mode):
    link=OUT/mode/"link"
    copytree(BASE/mode/"link",link,dirs_exist_ok=True)
    src=link/"src"
    def change(name,before,after):
        p=src/name
        s=p.read_text()
        if s.count(before)!=1:raise ValueError((name,before))
        p.write_text(s.replace(before,after))
    change("nes_menu_diagnostic.c","static char selected_rom[","char selected_rom[")
    p=src/"nes_savefile.c"
    s=p.read_text()
    s=s[:s.index("static void path_for")]+(ROOT/"src/nes/nes_open_bank1066.inc").read_text()+s[s.index("/* Invalid banks"):]
    s=s.replace("    char path[64];\n","").replace("    path_for(path,id,bank);\n","")
    for var in ("file","f"):
        s=s.replace("f_open(&"+var+",path,","open_bank(&"+var+",id,bank,")
    p.write_text(s)
    change("nes_checkpoint_host.c","static bool wait_flags",'''/* During the SXROM cold scrub the checkpoint port is itself held in reset.
 * Only a CRC-checked, idle boot-hold response authorizes releasing boot_hold. */
bool nes_sxrom_boot_ready(nes_state_exchange exchange)
{
    uint8_t rx[13];
    for(unsigned i=0;i<1024;i++)
        if(command(exchange,STATUS,0,NULL,rx) && rx[1]==(HELD|SAFE))return true;
    return false;
}

static bool wait_flags''')
    change("nes_checkpoint_gpio.inc","    delay_us(2000);","""    delay_us(2000);
    extern bool nes_sxrom_boot_ready(nes_state_exchange);
    if(nes_board_id==0x86 && !nes_sxrom_boot_ready(checkpoint_exchange))return false;""")
    if mode=="debug":
        for f in ("nes_checkpoint112.c","nes_menu_diagnostic.c","nes_budget210.c"):
            p=src/f;p.write_text(p.read_text().replace("1065","1066"))
if __name__=="__main__":
    for profile in ("debug","release"):prepare(profile)
