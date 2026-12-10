"""Replay the original quick slot with the full MMC5 CHR pin permutation."""
from bus_cart1155 import testbench as base,slot_arm,user_slot,BIN,TESTS
from prepare_cart1156 import BOARD,PRIOR,OUT,rom
from pathlib import Path
import re,struct,subprocess,tempfile,zlib,sys

def testbench(board):
    return base(board).replace("[21:18]==8", "[21:20]==2")

def run(user=True):
    board=BOARD
    raw=rom("zrev").read_bytes()
    data=user_slot() if user else (OUT/'zrev50-gameplay.bin').read_bytes()
    assert len(data)==22280 and zlib.crc32(raw)==0xf6e5c1a7
    with tempfile.TemporaryDirectory(prefix="cart1156-") as folder:
        work=Path(folder)
        (work/"tb.sv").write_text(testbench(board))
        (work/"imports.sv").write_text("import regs_savestates::*;")
        (work/"prg.bin").write_bytes(raw[16:524304])
        (work/"chr.bin").write_bytes(raw[524304:])
        (work/"slot.hex").write_text("".join(f"{x:016x}\n" for x, in struct.iter_unpack("<Q",data)))

        def tool(name,*args):
            log=OUT/(('slot-' if user else '')+f"{choice}-{name}.log")
            with log.open("wb") as f:
                rc=subprocess.run([BIN/(name+".exe"),*args],cwd=work,stdout=f,stderr=subprocess.STDOUT,timeout=3600)
            result=log.read_text(errors="replace")
            if rc.returncode or "** Error" in result or "** Fatal" in result:
                raise RuntimeError(result[-1500:])
            return result

        choice="new"
        qsf=(board/"board.qsf").read_text()
        tool("vlib","work")
        tool("vcom","-2008",*[board/n for n in re.findall(r"^set_global_assignment -name VHDL_FILE (rtl/\S+)",qsf,re.M)])
        files=re.findall(r"^set_global_assignment -name SYSTEMVERILOG_FILE ((?:rtl|sys)/\S+)",qsf,re.M)
        files+="cart_nrom.sv nes_probe.sv nes_local_memory.sv nes_native_ciram165.sv nes_checkpoint_memory.sv nes_checkpoint_spi.sv nes_rom_service.sv nes_native_arbiter165.sv nes_rom_physical.sv nes_exrom_voyage1073.sv".split()
        tool("vlog","-mfcu","-sv","+define+FF3_FITTED",board/files[0],"imports.sv",*[board/n for n in files[1:]],"tb.sv")
        for choice in ("cancel","full"):
            result=tool("vsim","-c","-L","altera_mf_ver","-suppress","3009","ff3_checkpoint_tb","+"+choice,"+move_up","-do","onerror {quit -code 1}; run -all; quit -f")
            assert "# PASS " in result,result[-500:]

if __name__=='__main__':
    run()
    run(False)
