# SPDX-License-Identifier: MIT
"""Stress the two clock domains of the row and column directory on the Quartus input RTL."""
import argparse
from pathlib import Path
import tempfile

from measure_nes_aperture1164 import ROOT, run_process
from test_nes_board1192 import QUESTA

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True)
    bench = "spool_directory1193_tb"
    with tempfile.TemporaryDirectory(prefix="columns1193-") as tmp:
        wd = Path(tmp)
        run_process(QUESTA / "vlib.exe", ["work"], wd, out / "lib.log")
        run_process(QUESTA / "vlog.exe", ["-sv", args.board.resolve() / "nes_row_spool1189.sv",
                    ROOT / "tests/nes-functional" / (bench + ".sv")], wd, out / "compile.log")
        log = run_process(QUESTA / "vsim.exe", ["-c", bench, "-do", "run -all; quit -f"],
                          wd, out / "sim.log")
        if "PASS1193 column directory" not in log:
            raise ValueError(out / "sim.log")
