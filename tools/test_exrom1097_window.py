"""Compare the previous and new CHR deadline guards using the same bus stimulus."""
import subprocess,tempfile
from pathlib import Path
from check_ff3_checkpoint_rtl import BIN
from prepare_exrom1097 import BOARD,BASE,ROOT,OUT

def run(board):
    tests=ROOT/"tests/nes-functional"
    n=(board/"rtl/nes.v").read_text()
    guard=n[n.index("wire sprite_wait,sprite_preview699;"):n.index("assign refresh    = corepause_active_delay")]
    module=n[n.index("module nes_sprite_wait1069("):].split("endmodule")[0]+"endmodule"
    pins=(tests/"voyage_pins1073.sv").read_text().split(" integer fd,")[0]
    reader=(tests/"voyage_window1076.svh").read_text().split("task window_check;")[0]
    reader=reader[reader.index("wire wready,"):].replace(".cpu_address_valid(1'b1)",".cpu_address_valid(competing)")
    bench=(tests/"exrom1097.svh").read_text().replace("@GUARD@",guard)
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)
        (p/"tb.sv").write_text("\x60timescale 1ns/1ps\n"+pins+
           "reg enable_reader=0,sample=0,competing=0;\n"+reader+bench+"\nendmodule\n"+module)
        (p/"imports.sv").write_text("import regs_savestates::*;")
        def call(exe,*args):
            result=subprocess.run([BIN/(exe+".exe"),*args],cwd=p,capture_output=True,timeout=100)
            log=(result.stdout+result.stderr).decode(errors="replace")
            if result.returncode or "** Error" in log or "** Fatal" in log:raise RuntimeError(log[-1400:])
            return log
        call("vlib","work")
        call("vlog","-mfcu","-sv",board/"rtl/regs_savestates.sv","imports.sv",board/"nes_exrom_voyage1073.sv",
             board/"cart_nrom.sv",board/"nes_rom_service.sv",board/"nes_rom_physical.sv","tb.sv")
        for phase in (0,1):
            log=call("vsim","-c","voyage_pins1073",*(["+old"] if board==BASE else []),
                     *(["+offset"] if phase else []),"-do","onerror {quit -code 1};run -all;quit -f")
            assert "# PASS ExROM" in log and log.count("# CHANGE")==6
            (OUT/f"guard-{board.parent.name}-{phase}.log").write_text(log)

if __name__=="__main__":
    for board in (BASE,BOARD):run(board)
