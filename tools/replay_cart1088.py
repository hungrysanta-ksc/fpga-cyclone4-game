"""Replay 1086 physical slots through SPI, pause, reader arbitration and both PSRAM lanes."""
import argparse
import re
import struct
import subprocess
import tempfile
import zlib
from pathlib import Path
from check_ff3_checkpoint_rtl import BIN
from prepare_cart1088 import OUT, PREVIOUS, ROOT, CARTS
from replay_cart1087 import verified

TESTS = ROOT / "tests/nes-functional"


def bench(board, oracle=False):
    original = (TESTS / "ff3_checkpoint_tb.sv").read_text()
    tb = original[:original.index(" wire [191:0] live_mapper")]
    tb += original[original.index(" // File indices"):original.index(" always @(posedge clk) begin\n   ack<=0;")]
    tb = tb.replace("always #5 clk", "always #22.727 clk")
    tb = tb.replace("reg [7:0] prg[0:524287]", "reg [7:0] pattern[0:131071], prg[0:262143]")
    tb = tb.replace("reg reset=1, pause_req=0, save_req=0, load_req=0;", "reg reset=1; wire pause_req,save_req,load_req,boot_hold;")
    tb = tb.replace("reg [63:0] get;", "wire [63:0] get;").replace("reg ack=0;", "wire ack;")
    tb = tb.replace(".DEVICE_CHR(USE_M9K)", ".CHR_RAM(0)").replace("mem(.clk(clk),.reset(reset),.paused(paused)", "mem(.clk(clk),.reset(reset),.paused(paused||boot_hold)")
    tb = tb.replace(".reset_nes(core_reset)", ".reset_nes(core_reset||boot_hold)").replace(".cold_reset(core_reset)", ".cold_reset(core_reset||boot_hold)")
    tb = tb.replace(".external_cpu_data(prg[ca[18:0]])", ".external_cpu_data(cpu_rom_data)").replace(".external_ppu_data(8'hff)", ".external_ppu_data(ppu_rom_data)")
    tb = tb.replace(".request_pause(pause_req)", ".request_pause(pause_req && rom_idle)")
    spi = (TESTS / "sxrom_slot1066.svh").read_text().split("@PACKET@")[0]
    tb += spi.replace("wire selected,miso,boot_hold;", "wire selected,miso;").replace(".drained(1'b1)", ".drained(rom_idle)")
    packet = (TESTS / "ff3_spi_tb.sv").read_text()
    packet = packet[packet.index(" reg [7:0] tx[13]"):packet.index(" endtask", packet.index(" task automatic packet"))+8]
    tb += packet.replace("ss=0;#100;", "ss=0;#300;").replace(";#60;sck=1;#45;", ";#190;sck=1;#150;").replace("#15;sck=0;", "#40;sck=0;").replace("#65;ss=1;#100;", "#200;ss=1;#450;")
    live = (board / "nes_live_joint.sv").read_text()
    ready = re.search(r"\.rom_ready\((rom_ready(?: && !state_sleep)?)\),\.rom_request\(rom_request\),\.rom_address", live)[1]
    pin = (TESTS / "mixed_boot1068.svh").read_text().split("integer cpu_samples=")[0]
    pin = pin.replace("wire ram_hit=(pa>=RAM_BASE && pa<RAM_BASE+RAM_SIZE);", "wire rom_idle; wire [7:0] plane1;")
    pin = pin.replace(".fill_request(!core_reset && !fill_pending)", ".fill_idle(rom_idle),.fill_request(1'b0)")
    pin = pin.replace(".rom_ready(core_ready)", ".chr_plane1(plane1),.rom_ready("+ready.replace("rom_ready","core_ready").replace("state_sleep","sleeping")+")")
    pin = pin.replace(".rom_data(mem_byte)", ".bg_word(plane1),.rom_data(mem_byte)").replace(".reset(reset)", ".reset(core_reset)")
    pin = pin.replace("prg[p[18:0]]", "prg[p[17:0]]")
    tb = tb.replace(" nes_probe core(", pin+"\n nes_probe core(")
    monitor = original[original.index(" task automatic check_resumed_cpu"):original.index(" function automatic byte file_byte")]
    tb += "\n"+monitor.replace("frame<2;", "frame<1;").replace("pixels=122880", "pixels=61440")
    if oracle:
        # Complement the full SPI replay with the old fast word driver, varying
        # only the pre-restore run/pause handoff. Check every ROM sample.
        tb = tb.replace("wire pause_req,save_req,load_req,boot_hold;", "reg pause_req=0,save_req=0,load_req=0,boot_hold=1;")
        tb = tb.replace("wire [63:0] get;", "reg [63:0] get;").replace("wire ack;", "reg ack=0;")
        driver = original[original.index(" always @(posedge clk) begin\n   ack<=0;"):original.index(" task automatic battery_byte")]
        tb = tb[:tb.index("reg ss=1,sck=0")] + driver + tb[tb.index(" task automatic check_resumed_cpu"):]
        return tb + (TESTS/"cart_samples1088.svh").read_text()+"\nendmodule"
    return tb + (TESTS / "cart_bus1088.svh").read_text() + "\nendmodule"


def run(m, old, oracle=False):
    board = (PREVIOUS if old else OUT) / f"board-{m}"
    rom = (Path.home() / "Downloads/test" / (CARTS[m][2]+".nes")).read_bytes()
    assert zlib.crc32(rom) == CARTS[m][3]
    data = verified(m,1)[36:]
    with tempfile.TemporaryDirectory(prefix="cart1088-") as folder:
        work = Path(folder)
        (work/"tb.sv").write_text(bench(board,oracle))
        (work/"imports.sv").write_text("import regs_savestates::*;")
        (work/"prg.bin").write_bytes(rom[16:262160])
        (work/"chr.bin").write_bytes(rom[262160:])
        (work/"slot.hex").write_text("".join(f"{x:016x}\n" for x, in struct.iter_unpack("<Q",data)))

        def tool(name,*args):
            trial = "samples" if oracle else "old" if old else "cancel" if "+cancel" in args else "full"
            log = OUT / f"bus-{m}-{trial}-{name}.log"
            with log.open("wb") as f:
                rc = subprocess.run([BIN/(name+".exe"),*args],cwd=work,stdout=f,stderr=subprocess.STDOUT,timeout=1800)
            result = log.read_text(errors="replace")
            if rc.returncode or "** Error" in result or "** Fatal" in result:
                raise RuntimeError(result[-1500:])
            return result

        qsf = (board/"board.qsf").read_text()
        tool("vlib","work")
        tool("vcom","-2008",*[board/n for n in re.findall(r"^set_global_assignment -name VHDL_FILE (rtl/\S+)",qsf,re.M)])
        files = re.findall(r"^set_global_assignment -name SYSTEMVERILOG_FILE ((?:rtl|sys)/\S+)",qsf,re.M)
        files += "cart_nrom.sv nes_probe.sv nes_local_memory.sv nes_native_ciram165.sv nes_checkpoint_memory.sv nes_checkpoint_spi.sv nes_rom_service.sv nes_native_arbiter165.sv nes_rom_physical.sv".split()
        tool("vlog","-mfcu","-sv","+define+FF3_FITTED",board/files[0],"imports.sv",*[board/n for n in files[1:]],"tb.sv")
        for choice in (["samples"] if oracle else ["old"] if old else ["cancel","full"]):
            result = tool("vsim","-c","-L","altera_mf_ver","-suppress","3009","ff3_checkpoint_tb","+"+choice,"-do","onerror {quit -code 1}; run -all; quit -f")
            assert ("# REPRO " if old else "# PASS ") in result, result[-500:]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", choices=("old","new","samples"))
    args = parser.parse_args()
    if args.only in (None,"samples"):
        for m in CARTS:
            run(m,False,True)
    for name in ("old","new"):
        if args.only in (None,name):
            for m in CARTS:
                run(m,name=="old")
