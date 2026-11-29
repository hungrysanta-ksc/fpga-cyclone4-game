"""Build two matched 1069 derivatives, retaining all other cartridge profiles."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from shutil import copytree
from boot_nes_column854 import build
from build_ff3_menu_client import LOADER_SOURCE
from prepare_compat1069 import OUT as PREVIOUS, edit

OUT = PREVIOUS.parent / "nes-compat1070"
CLIENT = OUT.parent / "nes-ff3-1050/client"


def program():
    body = (CLIENT / "body.bin").read_bytes()
    original = bytes.fromhex((CLIENT / "sink-program.hex").read_text())
    assert original == bytes.fromhex((PREVIOUS / "board-1/sink-program.hex").read_text())
    # Validate the 16-bit descriptor, then retain the SNES TMW value in $123a.
    # Both the direct register write and the independent HDMA table check use it.
    def replace(old, new):
        nonlocal body
        old, new = bytes.fromhex(old), bytes.fromhex(new)
        assert body.count(old) == 1 and len(new) <= len(old)
        body = body.replace(old, new.ljust(len(old), b'\xea'))
    replace("c9 18 00 f0 08 c9 1e 00 f0 03 4c af 27 8d 3a 12",
            "22 40 9a 00 b0 03 4c af 27 8d 3a 12")
    replace("ad 3a 12 c9 18 00 d0 05 a9 11 00 80 03 a9 00 00 85 7e",
            "ad 3a 12 85 7e")
    replace("ad 3a 12 c9 18 d0 06 a9 11 8d 2e 21 60 a9 00 8d 2e 21 60",
            "ad 3a 12 8d 2e 21 60")
    from build_nes_trace_replay import Code
    c = Code(0x9a40)
    c.emit(0x48, 0x29,0xf9,0xff, 0xc9,0x18,0)
    c.branch(0xd0,"invalid")
    c.emit(0x68,0x4a,0x29,3,0,0xda,0xaa)  # index 0..3, keep caller X
    table = c.base+len(c.data)+4+3+3+3
    c.long(0xbf,table)
    c.emit(0x29,255,0,0xfa,0x38,0x6b)
    c.label("invalid")
    c.emit(0x68,0x18,0x6b)
    assert table==c.base+len(c.data)
    c.emit(17,16,1,0,0)
    helper=c.finish()
    dest=OUT/"client"
    with TemporaryDirectory(prefix="nes1070-client-") as scratch:
        temp=Path(scratch)/"client"
        build(LOADER_SOURCE,temp,body,json.loads((CLIENT/"labels.json").read_bytes()),
              compact_mvn=True,minimum=2,short_pairs=True)
        copytree(temp,dest,dirs_exist_ok=True)
    image=bytearray(original)
    boot=bytes.fromhex((dest/"sink-program.hex").read_text())
    assert len(boot)==0x1400 and image[0x1a40:0x1a40+len(helper)]==b'\xff'*len(helper)
    image[:len(boot)]=boot
    image[0x1a40:0x1a40+len(helper)]=helper
    (dest/"sink-program.hex").write_bytes(b''.join(f'{v:02x}\n'.encode() for v in image))
    sfc=bytearray((dest/"sink165.sfc").read_bytes())
    sfc[0x1400:0x1c00]=image[0x1400:]
    (dest/"sink165.sfc").write_bytes(sfc)
    return image


def prepare():
    program()
    for mapper in (1,192):
        dst=OUT/f"board-{mapper}"
        copytree(PREVIOUS/dst.name,dst,dirs_exist_ok=True)
        if mapper==1:
            (dst/"sink-program.hex").write_bytes((OUT/"client/sink-program.hex").read_bytes())
            # Uniform windows are represented in the existing two raster bits;
            # a mid-frame change still needs an independently captured raw row.
            edit(dst,"nes_native_raster181.sv",
                 (" || (display_mask[4] && display_mask[2]!=display_mask[1])",""),
                 ("display_mask[1]!=normal_mask[1]","display_mask[2:1]!=normal_mask[2:1]"),
                 ("{2{line_mask[1]}}","(line_mask[3] ? line_mask[2:1] : 2'b00)"),
                 ("line_mask==0 &&","(line_mask & 8'hf9)==0 &&"),
                 ("display_mask!=0 &&","(display_mask & 8'hf9)!=0 &&"))
        else:
            for file in ("rtl/nes.v","nes_probe.sv"):
                edit(dst,file,("input wire cart_ppu_ready,","input wire cart_ppu_ready,cart_cpu_ready,"))
            edit(dst,"nes_probe.sv",(".cart_ppu_ready(cart_ppu_ready),",".cart_ppu_ready(cart_ppu_ready),.cart_cpu_ready(cart_cpu_ready),"))
            edit(dst,"nes_live_joint.sv",("wire cart_ppu_ready=rom_ppu_valid;","wire cart_ppu_ready=rom_ppu_valid,cart_cpu_ready=rom_cpu_valid;"))
            edit(dst,"rtl/nes.v",("nes_sprite_wait1069 wait_rom", """// The mapper consumed its CE on div10. Hold the open-bus sample on div11
// until the independent reader returns the addressed CPU byte.
wire cpu_window=!reset_noSS && !corepause_active && div_cpu==11 && !ppu_ce &&
                mr_int && prg_addr[15] && prg_allow;
nes_sprite_wait1069 wait_rom"""),
                 (".eligible(wait_eligible)",".eligible(wait_eligible || cpu_window)"),
                 (".response_valid(cart_ppu_ready)",".response_valid((!wait_eligible || cart_ppu_ready) && (!cpu_window || cart_cpu_ready))"),
                 ("assign rom_cpu_sample=((","assign rom_cpu_sample=!sprite_wait && (("),
                 ("if (!cpu_ce) begin\n\t\t\topen_bus_data","if (!cpu_ce && !sprite_wait) begin\n\t\t\topen_bus_data"))
    for mode in ("debug","release"):
        dest=OUT/mode/"link"
        copytree(PREVIOUS/mode/"link",dest,dirs_exist_ok=True)
        src=dest/"src"
        for name in ("nes_planner211.c","nes_native_sink165.c"):
            edit(src,name,("p->display_mask!=0x1e && p->display_mask!=0x18","(p->display_mask & 0xf9)!=0x18"))
        edit(src,"nes_planner211.c",("!raw&&p->display_mask==0x18?17:0",
             "raw ? 0 : ((p->display_mask & 2 ? 0 : 1) | (p->display_mask & 4 ? 0 : 16))"))
        if mode=="debug":
            for name in ("nes_menu_diagnostic.c","nes_checkpoint112.c","nes_budget210.c"):
                p=src/name;p.write_text(p.read_text().replace("debug1069","debug1070"))
if __name__=="__main__":prepare()
