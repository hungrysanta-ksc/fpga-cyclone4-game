"""Replay both mapper traces, test board load pins, then boot Lickle on its real CPU."""
import re
import sys
import subprocess
import tempfile
from pathlib import Path
from zlib import crc32
from prepare_compat1071 import LICKLE, OUT
from prepare_sxrom1065 import BOARD as SXROM
from prepare_nes_carts1056 import ROOT
from check_ff3_checkpoint_rtl import BIN


def test():
    tests=ROOT/"tests/nes-functional"
    board=OUT/"board"
    with tempfile.TemporaryDirectory(prefix="mmc1071-") as directory:
        d=Path(directory)
        def tool(name,label,*args,marker=None):
            log=OUT/(label+".log")
            with log.open("wb") as f:
                res=subprocess.run([BIN/(name+".exe"),*args],cwd=d,stdout=f,stderr=subprocess.STDOUT,timeout=1200)
            output=log.read_text(errors="replace")
            if res.returncode or "** Error" in output or "** Fatal" in output or (marker and marker not in output):
                raise RuntimeError(output[-2200:])
        def sim(top,label,marker,*args):
            tool("vsim",label,"-c","-L","altera_mf_ver",top,*args,"-do","onerror {quit -code 1}; run -all; quit -f",marker=marker)
        tool("vlib","library","work")
        tool("vlog","compile-readback","-sv",board/"nes_rom_loader.sv",board/"nes_rom_physical.sv",
             board/"nes_rom_boot.sv",tests/"readback1071_tb.sv")
        sim("readback1071_tb","readback","PASS readback mapping")
        tool("vlog","compile-rows","-sv",OUT/"board-sx/nes_native_compact181.sv",tests/"map_rows1071_tb.sv")
        sim("map_rows1071_tb","map-rows","PASS map rows")
        if sys.argv[1:] == ["--readback-only"]:
            return
        (d/"imports.sv").write_text("import regs_savestates::*;")
        for mapper,src in ((1,SXROM),(4,board)):
            tool("vlog",f"compile-{mapper}","-mfcu","-sv",src/"rtl/regs_savestates.sv","imports.sv",
                 src/"cart_nrom.sv",tests/"mixed1067_tb.sv")
            sim("mixed1067_tb",f"pins-{mapper}","PASS mapper=",f"-gMAPPER={mapper}","+trace="+str(OUT/f"cart-{mapper}.trace"))
        tool("vlog","compile-load","-sv","+define+TEST_MIXED_PINS",board/"nes_rom_loader.sv",tests/"ff3_load_count_tb.sv")
        sim("ff3_load_count_tb","load","PASS FF3 loader","-gBYTES=393216","-gPRG_BYTES=262144")
        raw=(Path.home()/"Downloads/test"/LICKLE[0]).read_bytes()
        assert crc32(raw)==LICKLE[1]
        (d/"prg.bin").write_bytes(raw[16:16+262144])
        (d/"chr.bin").write_bytes(raw[16+262144:])
        # Use the production divided clocks, tagged reads and competing tile fills.
        common=(tests/"mixed_boot1068.svh").read_text()
        common=common.replace("wire [7:0] cpu_rom_data,ppu_rom_data;","")
        common=common.replace("repeat(4000000)","repeat(16000000)")
        common=common.replace("RAM_BASE","22'h3fffff").replace("RAM_SIZE","0").replace("prg[p[18:0]]","prg[p[17:0]]").replace("prg[ca[18:0]]","prg[ca[17:0]]")
        common=common.replace("pattern[{p[17:4]", "pattern[{p[16:4]").replace("pattern[pa[17:0]]","pattern[pa[16:0]]")
        start=common.index(" // The primary OAM")
        common=common[:start]+common[common.index(" repeat(8)@(negedge clk);",start):]
        common=common.replace("cpu_samples<1000 || grants==0","cpu_samples<1000 || ppu_samples<4096 || grants<1000")
        (d/"boot.sv").write_text((tests/"mmc3_boot1071.svh").read_text()+common+"\nendmodule\n")
        qsf=(board/"board.qsf").read_text()
        tool("vcom","vhdl","-2008",*[board/n for n in re.findall(r"^set_global_assignment -name VHDL_FILE (rtl/\S+)",qsf,re.M)])
        files=re.findall(r"^set_global_assignment -name SYSTEMVERILOG_FILE ((?:rtl|sys)/\S+)",qsf,re.M)
        files+=["cart_nrom.sv","nes_probe.sv","nes_native_ciram165.sv","nes_local_memory.sv","nes_rom_service.sv","nes_native_arbiter165.sv","nes_rom_physical.sv"]
        tool("vlog","compile-boot","-mfcu","-sv",board/files[0],"imports.sv",*[board/f for f in files[1:]],"boot.sv")
        sim("mmc3_boot1071","boot","PASS mixed boot")

if __name__=="__main__":test()
