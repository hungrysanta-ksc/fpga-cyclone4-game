"""Select the two mixed NES 2.0 boards and their exact checkpoint sizes."""
from shutil import copytree
from prepare_ff12_1066 import OUT as BASE
from prepare_mixed_owner1068 import OUT
from prepare_nes_kirby1023 import edit


def prepare(mode):
    link=OUT/mode/"link"
    copytree(BASE/mode/"link",link,dirs_exist_ok=True)
    src=link/"src"
    edit(src,"nes_cartridge_header.h",
         (" if(c->format==NES_20) {", """ if(c->format==NES_20 && !c->submapper && c->wiring==2 &&
    c->prg_size==524288 && c->work_ram==0x70){
  if(c->mapper==191 && c->pattern_ram==5 && c->chr_size==131072)return 0x87;
  if(c->mapper==192 && c->pattern_ram==6 && c->chr_size==262144)return 0x88;
 }
 if(c->format==NES_20) {"""))
    edit(src,"nes_menu_diagnostic.c",
         (' [0x86-0x7c]="/sd2snes/nes-sx.bi3",', ''' [0x86-0x7c]="/sd2snes/nes-sx.bi3",
 [0x87-0x7c]="/sd2snes/nes-191.bi3",
 [0x88-0x7c]="/sd2snes/nes-192.bi3",'''))
    edit(src,"nes_mmc479.h",("nes_board_id<=0x86","nes_board_id<=0x88"))
    edit(src,"nes_savefile.c",("id.rom_bytes==0xc0000u","(nes_board_id==0x87 && id.rom_bytes==0xa0000u) || id.rom_bytes==0xc0000u"))
    edit(src,"nes_savefile.h",("if(nes_board_id==0x86)return 45840u;",
         """if(nes_board_id==0x87)return 1890u*8;
    if(nes_board_id==0x88)return 2146u*8;
    if(nes_board_id==0x86)return 45840u;"""))
    # The SD directory classifier, sorter and information screen are outside
    # the gameplay loop. Share their size-optimized helpers across objects.
    units=("sort","filetypes","sysinfo")
    if mode=="release":
        units+=("cfg","yaml","nes_savefile","nes_checkpoint_host")
        edit(src,"Makefile", ("CFLAGS += -Wa,-adhlns=$(OBJDIR)/$(<:.c=.lst)", ""),
             ("$(CC) $(ALL_CFLAGS) $^ --output","$(CC) $(filter-out -Wa%,$(ALL_CFLAGS)) $^ --output"))
    make=src/"Makefile"
    with make.open("a") as f:
        f.write("\n"+" ".join("$(OBJDIR)/"+u+".o" for u in units)+" : CFLAGS += -flto -Oz\n")
    for unit in units:
        (src/(unit+".c")).touch()
    if mode=="debug":
        for f in ("nes_menu_diagnostic.c","nes_checkpoint112.c","nes_budget210.c"):
            p=src/f
            p.write_text(p.read_text().replace("1066","1068"))


if __name__=="__main__":
    for mode in ("debug","release"):prepare(mode)
