"""Stretch the last pre-sample tick for any outstanding physical CHR read."""
from shutil import copytree
from prepare_exrom1096 import BOARD as BASE, edit, ROOT

OUT=BASE.parent.with_name("nes-cart1097")
BOARD=OUT/"ex5w"

def board():
    copytree(BASE,BOARD,dirs_exist_ok=True)
    edit(BOARD/"rtl/nes.v",
         ("""wire wait_eligible=!reset_noSS && !corepause_active && !cpu_ce && !cart_ce &&
   div_ppu==3 && ppumem_read && ppumem_addr[21:20]==2'b10 &&
   sprite_preview699 && !cycle[0];""",
          """// MMC5 can replace the physical BG page during an active read.
 // Hold only div3 (mapper write already retired), never the sample CE.
wire wait_eligible=!reset_noSS && !corepause_active && !cpu_ce && !cart_ce &&
   div_ppu==3 && ppumem_read && ppumem_addr[21:20]==2'b10;"""))

if __name__=="__main__":board()
