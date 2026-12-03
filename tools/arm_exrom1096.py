"""Add the wide MMC5 cartridge profile to both 1095 firmware links."""
from shutil import copytree
from prepare_exrom1096 import OUT,edit
from arm_exrom1095 import OUT as PREV


def generate(mode):
    link=OUT/mode/"link"
    copytree(PREV/mode/"link",link,dirs_exist_ok=True)
    src=link/"src"
    def change(name,*items):edit(src/name,*items)
    # Uninitialized scratch only. Startup clears the full BSS before main.
    # Do not match initialized .data, including the SRAM-resident D0 request.
    change("stm32f401.ld",("  .bss :","  .bss (NOLOAD) :"),
           ("    *(.bss)\n","    *(.ahbram)\n    *(.bss)\n"))
    change("nes_cartridge_header.h",("  if(c->mapper==5 && !c->submapper && c->wiring==2 && c->work_ram==0x77 &&",
           """  if(c->mapper==5 && !c->submapper && c->wiring==2 && c->work_ram==0x70 &&
     !c->pattern_ram && (c->prg_size==524288 || c->prg_size==1048576) && c->chr_size==1048576)return 0x90;
  if(c->mapper==5 && !c->submapper && c->wiring==2 && c->work_ram==0x77 &&"""))
    change("nes_menu_diagnostic.c",('"su\\0";','"su\\0" "ex5w\\0";'),("if(index>=20)","if(index>=21)"))
    change("nes_mmc479.h",("index<20 && ((0xf5fdeu","index<21 && ((0x1f5fdeu"),
           ("#define NES_CART_BYTES nes_cart_bytes","""#define NES_CART_BYTES nes_cart_bytes
/* BEGIN bit 0 selects preloaded PSRAM. Bit 2 selects 512 KiB PRG on ex5w. */
#define NES_BEGIN_SIZE ((nes_board_id==0x90 && nes_prg_bytes==0x80000u)?4u:0u)"""))
    change("nes_native165.c",("nes_board_id==0x8c && nes_cart_bytes>0x140000","nes_board_id==0x90"))
    change("nes_planner211.c",("(nes_board_id & 0xfe)!=0x8c","(nes_board_id & 0xfe)!=0x8c && nes_board_id!=0x90"))
    change("nes_savefile.c",("(nes_board_id==0x8c && id.rom_bytes==0x140000u)",
            "(nes_board_id==0x8c && id.rom_bytes==0x140000u) || (nes_board_id==0x90 && (id.rom_bytes==0x180000u || id.rom_bytes==0x200000u))"))
    # Both accepted PRG sizes share the same board ID. Recheck length too,
    # before a replaced file can cross the chosen PRG/CHR boundary.
    loader="nes_retail_preload1054.inc" if mode=="release" else "nes_h1_stm32.c"
    change(loader,("nes_image_id(header,f_size(&file))!=nes_board_id",
                   "f_size(&file)!=NES_CART_BYTES+16u || nes_image_id(header,f_size(&file))!=nes_board_id"),
           ("NES_ROM_BEGIN,0,3," if mode=="release" else "NES_ROM_BEGIN,0,2,",
            "NES_ROM_BEGIN,0,3|NES_BEGIN_SIZE," if mode=="release" else "NES_ROM_BEGIN,0,2|NES_BEGIN_SIZE,"))
    change("nes_h1_stm32.c",("(rx[4]&0xe0)","(rx[4]&0xc0)"))
    if mode=="release":
        change("nes_h1_stm32.c",("arg==3 && !s->flags","arg==(3|NES_BEGIN_SIZE) && !s->flags"))
    else:
        for n in ("nes_menu_diagnostic.c","nes_checkpoint112.c"):
            change(n,("debug1092","debug1096"))
        change("nes_checkpoint112.c",("DEBUG1092","DEBUG1096"))
        change("nes_budget210.c",("edition=1092","edition=1096"))
    for f in src.glob("nes_*.c"):f.touch()


if __name__=="__main__":
    for mode in ("debug","release"):generate(mode)
