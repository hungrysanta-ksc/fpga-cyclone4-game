"""Use the spare M9Ks for a leased 2/4 KiB snapshot and shrink its checkpoint extent."""
from shutil import copytree
from prepare_mixed_board1067 import board, OUT
from prepare_nes_kirby1023 import edit
from probe_mixed1067 import ROOT


def prepare(mapper):
    src=board(mapper)
    dst=OUT/f"shadow-{mapper}"
    copytree(src,dst,dirs_exist_ok=True)
    width,base=(11,0x20000) if mapper==191 else (12,0x2000)
    cut=(8192-(1<<width))//8
    edit(dst/"rtl","savestates.vhd",
         ("(96,97,1121,1377,1633,2657)",str(tuple([96,97]+[i-cut for i in [1121,1377,1633,2657]]))),
         ("aligned_word xor to_unsigned(512,10)",f"aligned_word-to_unsigned({(1536-cut)%1024},10)"),
         ("000014C400000000",f"{(2658-cut)*2:08X}00000000"))
    edit(dst,"nes_checkpoint_spi.sv",("WORDS=2658",f"WORDS={2658-cut}"))
    path=dst/"nes_chr_snapshot.sv"
    path.write_text((ROOT/"rtl/nes_mixed_snapshot1067.sv").read_text())
    live=dst/"nes_live_joint.sv"
    s=live.read_text().replace("nes_chr_snapshot snapshot(.fine_receipt(fine_receipt),.clean_pages(clean_pages),",
      f"assign fine_receipt=0; assign clean_pages={{8{{chr_unchanged}}}};\n nes_mixed_snapshot1067 #(.WIDTH({width}),.BASE(18'h{base:x})) snapshot(")
    s=s.replace(".changed_group(changed_group),.start", ".start")
    s=s.replace(",\n .ram_addr(RAM_ADDR),.oe_n(RAM_OE),.we_n(RAM_WE),.drive_data(sram_drive),.write_data(sram_data),.ram_q(RAM_DATA));",
      ");\n assign RAM_ADDR=0; assign RAM_OE=1; assign RAM_WE=1; assign sram_drive=0; assign sram_data=0;")
    assert ".ram_q(RAM_DATA)" not in s
    live.write_text(s)


if __name__=="__main__":
    for n in (191,192):prepare(n)
