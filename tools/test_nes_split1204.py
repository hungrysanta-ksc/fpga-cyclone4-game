# SPDX-License-Identifier: MIT
"""Replay map histories with independent, delayed delivery of screen tickets."""
import argparse
import shutil
import tempfile
from pathlib import Path

from measure_nes_aperture1164 import ROOT, run_process

RTL = ROOT / "src/nes/rtl/nes_split1204.sv"
TB = ROOT / "tests/nes-functional/split1204_tb.sv"


def simulate(out, questa):
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix="split1204-") as temp:
        wd = Path(temp)
        for path in (RTL, TB):
            shutil.copy(path, wd)
        shutil.copyfile(ROOT.parent/"probes/nes-share1184/source02/cold.bin", wd/"pages.bin")
        for name, args in (
            ("vlib", ["work"]),
            ("vlog", ["-sv", RTL.name, TB.name]),
            ("vsim", ["-c", "split1204_tb", "-do", "onerror {quit -code 1};run -all;quit -f"]),
        ):
            log = run_process(questa/(name+".exe"), args, wd, out/(name+".log"), 240)
        assert "PASS1204" in log
        shutil.copy(wd/"results.txt", out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("questa", type=Path)
    args = parser.parse_args()
    simulate(args.out, args.questa)
