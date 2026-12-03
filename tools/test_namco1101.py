"""Replay the hardware save, play, save again and compare after a cold restore."""
import re,struct,subprocess,tempfile,zlib
from pathlib import Path
from prepare_namco1101 import BOARD,ORIGINAL,OUT
from probe_namco1099 import path
from replay_cart1088 import bench,TESTS,BIN


def user_slot():
    data=(Path.home()/"Downloads/390210b2-40000-1a-Youkai Dou.nsv").read_bytes()
    assert len(data)==13228
    assert struct.unpack("<9I",data[:36])==(0x5353454e,1,0x390210b2,0x40000,1,13192,1,zlib.crc32(data[36:]),zlib.crc32(data[:32]))
    return data


def testbench(board):
    t=bench(board).replace(".chr_plane1(plane1),","")
    block=t[t.index(" packet(4,0,0);"):t.index(" if(core.core.multi_mapper")]
    t=t[:t.index("initial begin\n core.core.ppu.spriteeval")]+(TESTS/"namco1101.svh").read_text().replace("@LOAD@",block)+"\nendmodule"
    t=t.replace("WORDS=2658","WORDS=1649").replace("prg[0:262143]","prg[0:131071]").replace("prg[p[17:0]]","prg[p[16:0]]").replace("pattern[{p[17:4]","pattern[{p[16:4]")
    t=t.replace("nes_probe core(","wire state_push; wire [7:0] state_byte;\n nes_probe core(.half_size(1'b1),.cart_cpu_ready(cpu_valid),.cart_ppu_ready(ppu_valid),")
    t=t.replace(".stream_write(put)",".state_push(state_push),.state_byte(state_byte),.stream_write(put)")
    return t.replace("FF3 restored","Youkai restored").replace('   $display("Youkai restored','   if($countones(colors)<2)$fatal(1,"blank");\n   $display("Youkai restored')


def run(old):
    board=ORIGINAL if old else BOARD
    rom=path("you").read_bytes()
    assert zlib.crc32(rom)==0x390210b2
    data=user_slot()[36:]
    with tempfile.TemporaryDirectory(prefix="namco1101-") as folder:
        work=Path(folder)
        (work/"tb.sv").write_text(testbench(board))
        (work/"imports.sv").write_text("import regs_savestates::*;")
        (work/"prg.bin").write_bytes(rom[16:131088])
        (work/"chr.bin").write_bytes(rom[131088:])
        (work/"slot.hex").write_text("".join(f"{x:016x}\n" for x, in struct.iter_unpack("<Q",data)))

        def tool(name,*args):
            log=OUT/f"{choice}-{name}.log"
            with log.open("wb") as f:
                rc=subprocess.run([BIN/(name+".exe"),*args],cwd=work,stdout=f,stderr=subprocess.STDOUT,timeout=3600)
            result=log.read_text(errors="replace")
            if rc.returncode or "** Error" in result or "** Fatal" in result:
                raise RuntimeError(result[-1500:])
            return result

        choice="old" if old else "new"
        qsf=(board/"board.qsf").read_text()
        tool("vlib","work")
        tool("vcom","-2008",*[board/n for n in re.findall(r"^set_global_assignment -name VHDL_FILE (rtl/\S+)",qsf,re.M)])
        files=re.findall(r"^set_global_assignment -name SYSTEMVERILOG_FILE ((?:rtl|sys)/\S+)",qsf,re.M)
        files+="cart_nrom.sv nes_probe.sv nes_local_memory.sv nes_native_ciram165.sv nes_checkpoint_memory.sv nes_checkpoint_spi.sv nes_rom_service.sv nes_native_arbiter165.sv nes_rom_physical.sv".split()
        tool("vlog","-mfcu","-sv","+define+FF3_FITTED",board/files[0],"imports.sv",*[board/n for n in files[1:]],"tb.sv")
        for choice in (["old"] if old else ["cancel","full"]):
            result=tool("vsim","-c","-L","altera_mf_ver","-suppress","3009","ff3_checkpoint_tb","+"+choice,"+move_up","-do","onerror {quit -code 1}; run -all; quit -f")
            assert ("# REPRO " if old else "# PASS ") in result,result[-500:]
            if choice=="full":
                words=[int(l,16) for l in (work/"gameplay.hex").read_text().splitlines() if re.fullmatch("[a-fA-F0-9]{16}",l)]
                assert len(words)==1649
                (OUT/"gameplay.bin").write_bytes(struct.pack("<1649Q",*words))


if __name__=="__main__":
    run(True)
    run(False)
