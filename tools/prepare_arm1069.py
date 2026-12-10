"""Add exact 128 KiB cartridge geometries to both matched firmware profiles."""
from shutil import copytree
from prepare_compat1069 import OUT, PREV, edit


def prepare(mode):
    dst=OUT/mode/"link"
    copytree(PREV/mode/"link",dst,dirs_exist_ok=True)
    src=dst/"src"
    edit(src,"nes_cartridge_header.h",("} else if(c->format==NES_INES && c->work_ram<=1) {","""} else if(c->format==NES_INES && c->work_ram<=1) {
  if(c->prg_size==131072) {
   if(c->mapper==4 && c->wiring==1 && c->chr_size==131072)return 0x89;
   if(c->mapper==1 && c->wiring==2 && !c->chr_size)return 0x8a;
  }"""))
    edit(src,"nes_menu_diagnostic.c",('[0x88-0x7c]="/sd2snes/nes-192.bi3",','''[0x88-0x7c]="/sd2snes/nes-192.bi3",
 [0x89-0x7c]="/sd2snes/nes-tf.bi3",
 [0x8a-0x7c]="/sd2snes/nes-tb.bi3",'''))
    edit(src,"nes_mmc479.h",("nes_board_id==0x82 ||","nes_board_id==0x82 || nes_board_id==0x8a ||"))
    edit(src,"nes_savefile.c",("return (id.rom_bytes==0x40000u","return ((nes_board_id==0x8a && id.rom_bytes==0x20000u) || id.rom_bytes==0x40000u"))
    if mode=="debug":
        for f in ("nes_menu_diagnostic.c","nes_checkpoint112.c","nes_budget210.c"):
            p=src/f
            p.write_text(p.read_text().replace("1068","1069"))
    # Cold directory and menu code can use link-time size optimization.
    units=("cheat","cli","hwinfo")
    with (src/"Makefile").open("a") as f:
        f.write("\n"+" ".join("$(OBJDIR)/"+n+".o" for n in units)+" : CFLAGS += -flto -Oz\n")
    for n in units:(src/(n+".c")).touch()


if __name__=="__main__":
    for mode in ("debug","release"):prepare(mode)
