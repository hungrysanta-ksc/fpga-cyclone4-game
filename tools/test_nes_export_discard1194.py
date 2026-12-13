# SPDX-License-Identifier: MIT
"""Check invalid successor ownership and exact good-frame exporter handshakes."""
import argparse
from pathlib import Path
import tempfile

from measure_nes_aperture1164 import ROOT, run_process
from test_nes_board1192 import QUESTA


def verify(before, board, output):
    output.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="discard1194-") as temp:
        work = Path(temp)
        old = work/"export_pre1194.sv"
        source = (before/"nes_native_export203.sv").read_text()
        name = "module nes_native_export203 #("
        assert source.count(name) == 1
        old.write_text(source.replace(name, "module export_pre1194 #("))
        run_process(QUESTA/"vlib.exe", ["work"], work, output/"library.log")
        run_process(QUESTA/"vlog.exe", ["-sv", old, board/"nes_native_export203.sv",
                    board/"nes_capture_lease201.sv", ROOT/"tests/nes-functional/export_discard1194_tb.sv"],
                    work, output/"compile.log")
        log = run_process(QUESTA/"vsim.exe", ["-c", "export_discard1194_tb", "-do", "run -all;quit -f"],
                          work, output/"sim.log")
        if "PASS1194 invalid successor retained previous EA" not in log:
            raise ValueError("invalid successor or clean-frame differential failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("before", "candidate", "output"):
        parser.add_argument(name, type=Path)
    a = parser.parse_args()
    verify(a.before.resolve(), a.candidate.resolve(), a.output.resolve())
