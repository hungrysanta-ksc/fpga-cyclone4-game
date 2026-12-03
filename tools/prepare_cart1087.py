"""Restore slot-aware STOP on the two 1086 variants derived from board-21."""
from shutil import copytree
from prepare_cart1086 import OUT as PREVIOUS, CARTS, ROOT, edit
from quickload_fix1080 import board as slot_board

OUT = PREVIOUS.with_name("nes-cart1087")


def prepare():
    for m in CARTS:
        name = f"board-{m}"
        board = slot_board(PREVIOUS/name, OUT/name)
        # Only the two board IDs may differ from the already repaired VRC4 loader.
        reference = PREVIOUS.parent/"nes-fire1081/board-21/nes_rom_spi.sv"
        expected = reference.read_text().replace("snapshot<={8'h83",f"snapshot<={{8'h{CARTS[m][0]:02x}")
        assert expected == (board/"nes_rom_spi.sv").read_text()
    for mode in ("debug","release"):
        dst=OUT/mode/"link"
        copytree(PREVIOUS/mode/"link",dst,dirs_exist_ok=True)
        if mode=="debug":
            src=dst/"src"
            for f in ("nes_checkpoint112.c","nes_menu_diagnostic.c"):
                edit(src,f,("debug1086","debug1087"))
            edit(src,"nes_checkpoint112.c",("DEBUG1086","DEBUG1087"))
            edit(src,"nes_budget210.c",("edition=1086","edition=1087"))
            (src/"nes_h1_stm32.c").touch()


if __name__=="__main__":
    prepare()
