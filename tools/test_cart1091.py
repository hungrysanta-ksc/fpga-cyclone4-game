"""Compare both real board dividers with identical granted addresses and READ16."""
import re
import subprocess
import tempfile
import zlib
from pathlib import Path
from check_ff3_checkpoint_rtl import BIN
from prepare_cart1091 import BOARDS, OUT, ROOT

D=Path.home()/"Downloads"
ROMS={"ff2":D/"test/Final Fantasy II (J-K_v1.01_261012) (rel.quitDream).nes",
      "mickey":D/"Mickey3 (K).nes"}
TEST=ROOT/"tests/nes-functional"


def simulate(name,fix,*,board_path=None,output=None,fixture=None,log_name=None,cartridge=None):
    cpu=name=="ff2"
    raw=cartridge if cartridge is not None else ROMS[name].read_bytes()
    if cartridge is None:assert zlib.crc32(raw)==(0xcfb3ce5b if cpu else 0xab824a1c)
    board=board_path or (OUT/name if fix else BOARDS[name])
    output=output or OUT
    log_name=log_name or name
    tb=(TEST/"cart_deadline1091.sv").read_text()
    base=(TEST/"fire1083_battle_fetch.sv").read_text()
    bus=base[base.index("nes_rom_early service"):base.index("integer tick=")]
    bus=bus.replace("return p[7:0];","return prg[p[18:0]];")
    extra=", .cart_byte_ready(CPU?cpu_ok:(ppu_ok || bad))" if fix else ""
    if cpu:
        extra+=", .request_pause(1'b0), .request_load(1'b0), .request_save(1'b0), .state_rdata(8'b0), .stream_read(64'b0), .stream_done(1'b0)"
    tb=(tb.replace("@CPU@",str(int(cpu))).replace("@FIX@",str(int(fix)))
        .replace("@BUS@",bus).replace("@LAST@",str(raw[4]*16384-1))
        .replace("@EXTRA@",extra).replace("@HOLD@","assign hold="+("core.core.cart_hold;" if fix else "0;"))
        .replace("core.core.shadow_slot_check","core.shadow_slot" if cpu else "1'b0")
        .replace("@BYTE@","prg['h3ff10]" if cpu else "pattern['h7ff]"))
    if fixture:
        tb=fixture(tb)
    with tempfile.TemporaryDirectory(prefix="deadline1091-") as td:
        work=Path(td)
        n=16+raw[4]*16384
        (work/"prg.bin").write_bytes(raw[16:n])
        (work/"chr.bin").write_bytes(raw[n:])
        (work/"imports.sv").write_text("import regs_savestates::*;")
        (work/"tb.sv").write_text(tb)
        def tool(exe,*args,tag=""):
            p=output/f"{log_name}-{int(fix)}-{exe}{tag}.log"
            with p.open("w") as log:
                r=subprocess.run([BIN/(exe+".exe"),*args],stdout=log,stderr=subprocess.STDOUT,cwd=work,timeout=240)
            s=p.read_text(errors="replace")
            if r.returncode or "** Error" in s or "** Fatal" in s:
                raise RuntimeError(p.name)
            return s
        qsf=(board/"board.qsf").read_text()
        tool("vlib","work")
        tool("vcom","-2008",*[board/f for f in re.findall(r"^set_global_assignment -name VHDL_FILE (rtl/\S+)",qsf,re.M)])
        files=re.findall(r"^set_global_assignment -name SYSTEMVERILOG_FILE ((?:rtl|sys)/\S+)",qsf,re.M)
        files+="cart_nrom.sv nes_probe.sv nes_rom_physical.sv nes_rom_service.sv nes_native_arbiter165.sv".split()
        tool("vlog","-mfcu","-sv",board/files[0],"imports.sv",*[board/f for f in files[1:]],"tb.sv")
        for phase in (1,2):
            log=tool("vsim","-c","-L","altera_mf_ver","-suppress","3009","cart_deadline1091",
                     f"+phase{phase}","-do","onerror {quit -code 1}; run -all; quit -f",tag=str(phase))
            assert "# PASS deadline replay" in log


if __name__=="__main__":
    import sys
    for name in sys.argv[1:] or BOARDS:
        for fix in (False,True):
            simulate(name,fix)
