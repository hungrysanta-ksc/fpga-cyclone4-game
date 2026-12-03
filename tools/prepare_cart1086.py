"""Add two discrete 256 KiB PRG / 128 KiB CHR profiles to the 1085 SD roots."""
from shutil import copytree
from prepare_cart_state1059 import OUT as BASE
from prepare_surom1085 import OUT as PREVIOUS, ROOT, edit

OUT = PREVIOUS.with_name("nes-cart1086")
# Mapper -> image id, suffix, local reference ROM stem, CRC32
CARTS = {10:(0x7e,"m10","Fire Emblem Gaiden (K)",0x7c1cf5fe),
         190:(0x7f,"m190","Magic Kid GooGoo",0x12332a62)}


def board(m):
    code = CARTS[m][0]
    dst = OUT / f"board-{m}"
    copytree(BASE / "board-21", dst, dirs_exist_ok=True)
    path = dst / "cart_nrom.sv"
    glue = path.read_text().split('// SPDX-License-Identifier: MIT')[0]
    glue = glue.replace("input wire game158_preview_write,", "input wire ppu_fetch,game158_preview_write,")
    glue = glue.replace("nes_cart1056 #(.MAPPER(21)) cartridge(",
                        f"nes_cart1086 #(.MAPPER({m})) cartridge(.ppu_read(ppu_fetch && chr_read),")
    path.write_bytes((glue + (ROOT/"rtl/nes_cart1086.sv").read_text()).encode())
    edit(dst,"nes_rom_spi.sv",("snapshot<={8'h83",f"snapshot<={{8'h{code:x}"))
    edit(dst,"nes_probe.sv",("64'h0015",f"64'h{m:04x}"))
    edit(dst,"rtl/nes.v",("cart_top multi_mapper (","cart_top multi_mapper (.ppu_fetch(ppu_ce),"),
         ("(prg_addr[15:12]==9 || (prg_addr[15:12]>=11 && prg_addr[15:12]<=14))",
          "(prg_addr[15:12]>=11)" if m==10 else "(prg_addr[15] && prg_addr[13])"))


def arm(mode):
    dst=OUT/mode/"link"
    copytree(PREVIOUS/mode/"link", dst, dirs_exist_ok=True)
    src=dst/"src"
    edit(src,"nes_menu_diagnostic.c",('[0x7d-0x7c]="chrram",',
         '[0x7d-0x7c]="chrram", [0x7e - 0x7c]="m10", [0x7f-0x7c]="m190",'))
    edit(src,"nes_cartridge_header.h",("if(!c->wiring && c->prg_size==262144 && c->chr_size==131072) {",
         """if(c->prg_size==262144 && c->chr_size==131072) {
   if(c->mapper==10 && c->wiring==2)return 0x7e;
   if(c->wiring)return 0;
   if(c->mapper==190)return 0x7f;"""))
    # All three checkpoint calls share one bounded bitmap. Keep pattern RAM
    # classification independent from the presence of battery-backed PRG RAM.
    header=src/"nes_mmc479.h"
    text=header.read_text()
    old=next(line for line in text.splitlines() if line.startswith("#define NES_CHECKPOINT_BOARD"))
    slots=(0x7d,0x7e,0x7f,0x82,0x83,0x84,0x85,0x86,0x87,0x88,0x8a,0x8c,0x8d,0x8e,0x8f)
    mask=sum(1 << (code-0x7c) for code in slots)
    header.write_text(text.replace(old, f"""#define NES_CHECKPOINT_BOARD nes_checkpoint_available()
static __attribute__((noinline,unused)) int nes_checkpoint_available(void){{
 unsigned index=nes_board_id-0x7cu;
 return index<20 && ((0x{mask:x}u >> index)&1u);
}}"""))
    for f in ("nes_checkpoint_gpio.inc","nes_menu_play.inc"):
        edit(src,f,("nes_board_id==0x82 || nes_board_id==0x8d",
                    "nes_board_id==0x7f || nes_board_id==0x82 || nes_board_id==0x8d"))
    if mode=="debug":
        for f in ("nes_checkpoint112.c","nes_menu_diagnostic.c"):
            edit(src,f,("debug1085","debug1086"))
        edit(src,"nes_checkpoint112.c",("DEBUG1085","DEBUG1086"))
        edit(src,"nes_budget210.c",("edition=1085","edition=1086"))
    (src/"nes_h1_stm32.c").touch()


if __name__=="__main__":
    import sys
    for arg in sys.argv[1:] or ["10","190","debug","release"]:
        if arg.isdecimal(): board(int(arg))
        else: arm(arg)
