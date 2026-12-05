"""Keep restored CPU and PPU addresses off the ROM bus during checkpoint transfer."""
from shutil import copytree
from prepare_cart1087 import OUT as PREVIOUS, ROOT, CARTS, edit

OUT = PREVIOUS.with_name("nes-cart1088")


def prepare():
    for m in CARTS:
        board = OUT / f"board-{m}"
        copytree(PREVIOUS / board.name, board, dirs_exist_ok=True)
        edit(board, "nes_live_joint.sv",
             (".rom_ready(rom_ready),.rom_request(rom_request)",
              """// A partial CPU/mapper word can expose a transient PRG address.
 // Keep the port drained for checkpoint SPI. Already issued replies still retire.
 .rom_ready(rom_ready && !state_sleep),.rom_request(rom_request)"""))
    for mode in ("debug", "release"):
        dst = OUT / mode / "link"
        copytree(PREVIOUS / mode / "link", dst, dirs_exist_ok=True)
        if mode == "debug":
            src = dst / "src"
            for f in ("nes_checkpoint112.c", "nes_menu_diagnostic.c"):
                edit(src, f, ("debug1087", "debug1088"))
            edit(src, "nes_checkpoint112.c", ("DEBUG1087", "DEBUG1088"))
            edit(src, "nes_budget210.c", ("edition=1087", "edition=1088"))
            (src / "nes_h1_stm32.c").touch()


if __name__ == "__main__":
    prepare()
