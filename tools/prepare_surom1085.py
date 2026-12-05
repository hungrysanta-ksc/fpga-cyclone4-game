"""Build a 512 KiB MMC1 with a single battery bank from the 256 KiB board."""
from shutil import copytree
from prepare_nes_kirby1023 import edit
from prepare_sh21084 import OUT as PREVIOUS
from prepare_sh21082 import OUT as RELEASE
from prepare_zelda_title1065 import BOARD as MMC1
from probe_mmc1_1063 import ROOT

OUT = PREVIOUS.with_name("nes-surom1085")
PROFILE = 0x8f
ROM = "Final Fantasy I (J-K_v1.0_261122)"


def board():
    dst = OUT / "board"
    copytree(MMC1, dst, dirs_exist_ok=True)
    # Share the outer PRG pin with SXROM. The battery only has A0..A12.
    edit(dst, "cart_nrom.sv",
         ("assign prg_aout=", """wire [18:0] outer_prg;
nes_sxrom_address1065 pins(mapper_state[4],chr_ain_orig[12],mapper_state[9:5],
 mapper_state[14:10],prg,prg_ain[12:0],outer_prg,);
assign prg_aout="""),
         ("{7'd0,prg}", "{6'd0,outer_prg}"))
    with (dst / "cart_nrom.sv").open("a") as cart:
        cart.write("\n" + (ROOT / "rtl/nes_sxrom_address1065.sv").read_text())
    for name in ("nes_source_epoch207", "nes_rom_loader", "nes_rom_boot"):
        edit(dst, name + ".sv", ("20'h40000", "20'h80000"))
    edit(dst, "nes_rom_service.sv", ("25'h40000", "25'h80000"))
    edit(dst, "nes_rom_loader.sv", ("12'h3ff", "12'h7ff"))
    edit(dst, "nes_rom_spi.sv", ("snapshot<={8'h85", "snapshot<={8'h8f"))
    edit(dst, "nes_probe.sv", ("21'h03ffff", "21'h07ffff"))
    # Saturation is known one BEGIN in advance. Keep the wide comparison
    # off the 168 MHz counter's enable input, including consecutive BEGINs.
    edit(dst, "nes_source_epoch207.sv",
         ("reg exhausted;", "reg exhausted, last_epoch;"),
         ("serial<=0;exhausted<=0;", "serial<=0;exhausted<=0;last_epoch<=0;"),
         ("""if(serial==32'hffffffff)exhausted<=1;
   else begin serial<=next_serial;end""", """if(last_epoch)exhausted<=1;
   else begin
    serial<=next_serial;
    last_epoch<=serial==32'hfffffffe;
   end"""),
         ("""// This loader accepts exactly256KiB PRG+128KiB CHR-ROM, including its32KiB
 // mirror mode. A future CHR-RAM loader must change this admission contract.""",
          "// This board accepts exactly 512 KiB of PRG ROM and uses CHR RAM."))


def arm(mode):
    dst = OUT / mode / "link"
    base = PREVIOUS if mode == "debug" else RELEASE
    copytree(base / mode / "link", dst, dirs_exist_ok=True)
    src = dst / "src"
    edit(src, "nes_menu_diagnostic.c", ('[0x85-0x7c]="m1",', '[0x85-0x7c]="m1", [0x8f-0x7c]="su",'))
    edit(src, "nes_mmc479.h", ("nes_board_id==0x8e", "(nes_board_id & 0xfe)==0x8e"))
    header = src / "nes_cartridge_header.h"
    code = header.read_text()
    start = code.index(" if(c->mapper==1 && (c->wiring&14)")
    end = code.index(" if(c->mapper==4 && c->wiring==1", start)
    code = code[:start] + """ if(c->prg_size==524288) {
  if(c->mapper==1 && (c->wiring&14)==2 && !c->chr_size) {
   if(c->format==NES_INES && (!c->work_ram || c->work_ram==4))return 0x86;
   if(c->format==NES_20 && !c->submapper && c->pattern_ram==7) {
    if(c->work_ram==0x90)return 0x86;
    if(c->work_ram==0x70)return 0x8f;
   }
   return 0;
  }
  if(c->wiring==2) {
   if(c->format==NES_20 && !c->submapper && c->work_ram==0x70) {
    if(c->mapper==191 && c->pattern_ram==5 && c->chr_size==131072)return 0x87;
    if(c->pattern_ram==6) {
     if(c->mapper==192 && c->chr_size==262144)return 0x88;
     if(c->mapper==165 && c->chr_size==131072)return 0x8e;
    }
   }
   if(c->format==NES_INES && c->work_ram<=1 && c->mapper==165 && c->chr_size==131072)return 0x8e;
  }
 }
""" + code[end:]
    header.write_text(code)
    if mode == "debug":
        for name in ("nes_checkpoint112.c", "nes_menu_diagnostic.c"):
            edit(src, name, ("debug1084", "debug1085"))
        edit(src, "nes_checkpoint112.c", ("DEBUG1084", "DEBUG1085"))
        edit(src, "nes_budget210.c", ("edition=1084", "edition=1085"))
    (src / "nes_h1_stm32.c").touch()


if __name__ == "__main__":
    board()
    for variant in ("debug", "release"):
        arm(variant)
