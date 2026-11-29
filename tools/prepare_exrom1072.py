"""Route the verified legacy CHR-RAM cartridge to the existing MMC5 board."""
from shutil import copytree
from prepare_compat1069 import edit
from prepare_compat1071 import OUT as PREVIOUS
from probe_exrom1072 import OUT


def prepare():
    for mode in ("debug","release"):
        link=OUT/mode/"link"
        copytree(PREVIOUS/mode/"link",link,dirs_exist_ok=True)
        src=link/"src"
        edit(src,"nes_cartridge_header.h",("} else if(c->format==NES_INES && c->work_ram<=1) {",
            """} else if(c->format==NES_INES && c->work_ram<=1) {
  /* Provisional: the loader resolves ambiguous MMC5 RAM/PPU wiring by full-file CRC. */
  if(c->mapper==5 && c->wiring==2 && c->prg_size==1048576 && !c->chr_size)return 0x84;"""))
        name,crc=("nes_h1_stm32.c","expected_crc") if mode=="debug" else ("nes_retail_preload1054.inc","~crc")
        edit(src,name,(f"{crc}!=0x9ac62bb9u",f"{crc}!=0x9ac62bb9u && {crc}!=0xf0bb7202u"))
        if mode=="debug":
            for name in ("nes_menu_diagnostic.c","nes_checkpoint112.c"):
                edit(src,name,("debug1071","debug1072"))
            edit(src,"nes_checkpoint112.c",("DEBUG1071 seq","DEBUG1072 seq"))
            edit(src,"nes_budget210.c",("movement->edition=1071","movement->edition=1072"))


if __name__=="__main__":
    prepare()
