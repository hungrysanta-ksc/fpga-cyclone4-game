"""Build from the last shipped route of each profile. Keep old evidence immutable."""
import sys
import struct
import zipfile
from zlib import crc32
from build_ff3_menu_client import overlay
from shutil import copytree
from prepare_cart1091 import ROOT, OUT as PRIOR, edit

OUT=PRIOR.with_name("nes-cart1092")
SOURCES={
    "m10":"nes-cart1088/verified-10/inputs",
    "m190":"nes-cart1088/verified-190/inputs",
    "m165x":"nes-cart1089/fit/inputs",
    "sx16":"nes-cart1091/fit-ff2/inputs",
    "m7":"nes-carts1059/board-7",
    "192":"nes-compat1070/board-192",
    "tb":"nes-compat1070/board-1",
    "sx":"nes-compat1071/board-sx",
    "m5":"nes-dq4-movement1061/board",
    "ex5":"nes-exrom1077/board",
    "chrram":"nes-ff3-movement1052/board-c",
    "m21":"nes-fire1081/board-21-final2",
    "m165":"nes-fire1084/board",
    "191":"nes-mixed1068/lanes-191",
    "m1":"nes-mmc1-1065/board-zelda",
    "su":"nes-surom1085/board",
    "vrc6":"nes-vrc61080/board",
    "retail-m5":"nes-carts1059/board-5",
    "retail-chrram":"nes-pair1054/board-ram-retail",
}
OLD=bytes.fromhex('6848293010c93010d013')
NEW=bytes.fromhex('6848293000c93000d013')


def board(name):
    d=OUT/name
    copytree(OUT.parent/SOURCES[name],d,dirs_exist_ok=True)
    h=d/"sink-program.hex"
    b=bytes.fromhex(h.read_text())
    assert len(b)==7168 and b.count(OLD)==1
    menu,_=overlay(turbo=True,shoulders=True)
    updated=b[:5120]+menu+b[5120+len(menu):]
    assert updated==b.replace(OLD,NEW)
    h.write_text(updated.hex("\n")+"\n",newline="\n")
    if name=="sx16":
        ff2(d)


def ff2(d):
    # PPU A12 may change the outer PRG bit even between div11 and div12.
    # Use raw counter values for eligibility, never a gated CE.
    edit(d,"rtl/nes.v",
         ("div_cpu==11 && !ppu_ce && mr_int", "(div_cpu==11 || div_cpu==12) && mr_int"),
         ("wire cart_hold;\nwire cart_window","wire cart_window"),
         ("assign cpu_ce = (div_cpu == div_cpu_n);", "wire cart_hold;\nassign cpu_ce = (div_cpu == div_cpu_n) && !cart_hold;"),
         ("assign ppu_ce = (div_ppu == div_ppu_n);", "assign ppu_ce = (div_ppu == div_ppu_n) && !cart_hold;"))
    # The menu already samples (cancel || !active_sync[1]) on host_clk.
    # Share that edge with the offer counter instead of a second 168->84
    # MHz path. The menu STOP mask and the one-cycle counter delay remain.
    edit(d,"nes_menu_reply.sv",
         ("output wire [7:0] pending,", "output wire phase_clear, output wire [7:0] pending,"),
         ("assign pending=cancelled","assign phase_clear=cancelled;\n assign pending=cancelled"))
    edit(d,"nes_screen_status151.sv",
         (" nes_display1010 trace(", " wire phase_clear;\n nes_display1010 trace("),
         (".cancel(trace_cancel),", ".cancel(phase_clear),"),
         (" nes_menu_reply menu("," nes_menu_reply menu(.phase_clear(phase_clear),"))
    edit(d,"nes_display1010.sv",
         (" reg clear_record;", ""),
         ("  clear_record<=reset || !active || cancel;", ""),
         ("phase_clock<=clear_record ?", "phase_clock<=cancel ?"))


def renderer():
    with zipfile.ZipFile(PRIOR/"NES-1091-DEBUG-SD-ROOT.zip") as z:
        raw=z.read("sd2snes/gbc_snes.bin")
    assert crc32(raw)==0xb6ed88f2 and sum(raw)&65535==struct.unpack_from("<H",raw,0x7fde)[0]
    # RGB774 calls the WRAM menu through a second guard while uploading.
    # Remove only START tests. Keep the active-state and both-shoulder gates.
    for old,new in [
        ("ad18422930c930d010ad19422910f0092200a07e","ad18422930c930d010eaeaeaeaeaeaea2200a07e"),
        ("ad18422930c930f0034cd0a2ad19422910d0034cd0a2","ad18422930c930f0034cd0a2eaeaeaeaeaeaeaeaeaea")]:
        a,b=bytes.fromhex(old),bytes.fromhex(new)
        assert raw.count(a)==1 and len(a)==len(b)
        raw=raw.replace(a,b)
    check=sum(raw)&65535
    return raw[:0x7fdc]+struct.pack("<HH",check^65535,check)+raw[0x7fe0:]


def arm(mode):
    link=OUT/mode/"link"
    copytree(PRIOR/mode/"link",link,dirs_exist_ok=True)
    edit(link/"src","sgb.h",("0xb6ed88f2u",f"0x{crc32(renderer()):08x}u"))
    for name in ("memory.c","sgb.c"):
        (link/"src"/name).touch()
    if mode=="debug":
        for name in ("nes_checkpoint112.c","nes_menu_diagnostic.c"):
            edit(link/"src",name,("debug1091","debug1092"))
        edit(link/"src","nes_checkpoint112.c",("DEBUG1091","DEBUG1092"))
        edit(link/"src","nes_budget210.c",("edition=1091","edition=1092"))
        (link/"src/nes_h1_stm32.c").touch()


if __name__=="__main__":
    for name in sys.argv[1:]:
        board(name) if name in SOURCES else arm(name)
