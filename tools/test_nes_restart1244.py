# SPDX-License-Identifier: MIT
"""Check the fitted sink against M4 traffic and feed every SPI reply back to the M4."""
from pathlib import Path
import shutil
import sys
import tempfile

from arm_nes_restart1244 import execute
from test_nes_sram1211 import run_process


def check(out, questa, board, arm, prepare=None):
    out.mkdir()
    with tempfile.TemporaryDirectory() as t:
        wd = Path(t)
        names = ("nes_domain_reset124 nes_e0_store1194 nes_sink_spi165 nes_sink_bus165 "
                 "nes_sink_bridge165 nes_menu_reply nes_display1010 nes_screen_status151").split()
        files = [n+".sv" for n in names]
        for name in files + ["sink-program.hex"]:
            shutil.copy(board/name, wd)
        for name in ("wire.txt", "expected.txt"):
            shutil.copy(arm/name, wd)
        tb = "restart1244_tb.sv"
        shutil.copy(Path(__file__).resolve().parents[1]/"tests/nes-functional"/tb, wd)

        if prepare:prepare(wd/tb,board)

        def sim(name, args):
            return run_process(questa/(name+".exe"), args, wd, out/(name+".log"), 300)

        sim("vlib", ["work"])
        sim("vlog", ["-sv", *files, tb])
        try:
            log = sim("vsim", ["-c", "restart1244_tb", "-do", "run -all; quit -f"])
        finally:
            if (wd/"feedback.txt").exists():
                shutil.copy(wd/"feedback.txt", out)
        for name in ("busy.txt","egress.tsv"):
            shutil.copy(wd/name,out)
        assert (out/"egress.tsv").read_text()==(arm.parent/"segment02/stop-6/arrivals.tsv").read_text()
        assert "PASS1244 packets=112" in log and "** Fatal:" not in log
        replies = [bytes.fromhex(s) for s in (out/"feedback.txt").read_text().splitlines()]
        assert len(replies) == 116
        bus, _ = execute(arm, replies)
        assert bus == [bytes.fromhex(s.split(" ",1)[1]) for s in (arm/"wire.txt").read_text().splitlines()]
        print("PASS1244 ARM feedback", len(replies), "wire transactions", len(bus))


if __name__ == "__main__":
    check(*map(Path, sys.argv[1:5]))
