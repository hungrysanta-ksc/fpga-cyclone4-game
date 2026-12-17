# SPDX-License-Identifier: MIT
"""Compare every qualified SRAM transfer and held data word against 1192."""
import argparse
import tempfile
from pathlib import Path

from measure_nes_aperture1164 import run_process, ROOT
from test_nes_board1192 import QUESTA


def verify(old, board, output):
    output.mkdir(parents=True)
    bench = ROOT / "tests/nes-functional"
    with tempfile.TemporaryDirectory(prefix="queue1193-") as job:
        work = Path(job)
        unit = "nes_native_queue1191"
        reference = (old / (unit + ".sv")).read_text()
        if reference.count("module " + unit + "(") != 1:
            raise ValueError("expected 1192 queue")
        baseline = work / "reference.sv"
        baseline.write_text(reference.replace("module " + unit + "(", "module nes_queue_before1193("))
        sources = [board / (name + ".sv") for name in
                   ("nes_domain_reset124", "nes_native_mailbox165", unit)]
        run_process(QUESTA/"vlib.exe", ["work"], work, output/"lib.log")
        run_process(QUESTA/"vlog.exe", ["-sv", *sources, baseline, bench/"input_queue1191_tb.sv",
                    bench/"queue_compare1193.sv"], work, output/"compile.log")
        log = run_process(QUESTA/"vsim.exe", ["-c", "-L", "altera_mf_ver", "input_queue1191_tb", "-do",
                          "onerror {quit -code 1}; run -all; quit -f"], work, output/"unit.log")
        if "PASS1191 input ring" not in log:
            raise ValueError("queue, wrap, backpressure or STOP check failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("old", "board", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    verify(args.old.resolve(), args.board.resolve(), args.output.resolve())
