# SPDX-License-Identifier: MIT
"""Run the final linked ARM with one of the 65816 polling and DMA schedules."""
import argparse
from pathlib import Path

from measure_nes_aperture1164 import ROOT
from replay_nes_lease1185 import run

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--mesen", type=Path, required=True)
    parser.add_argument("--fixed-captures", type=Path)
    parser.add_argument("--series", type=Path, help="Measured series from the board under test")
    parser.add_argument("--pair-dir", type=Path)
    parser.add_argument("--pair-role", type=int, choices=(0, 1), default=0)
    parser.add_argument("--boot-lead-only", action="store_true")
    parser.add_argument("--visible-budget", action="store_true")
    parser.add_argument("--reentry-clocks", type=int, default=0, help="Test-only floor following prior op7 receipt")
    parser.add_argument("--mode", choices=("ok","stopside","stop_last_oam"), default="ok")
    args = parser.parse_args()
    source = ROOT.parent / "probes/nes-input1192"
    args.scan = args.series or source / "series01"
    args.input_returns = args.scan / "returns0.txt"
    args.ready_profile = args.scan / "blocks0.txt"
    args.production_elf = source / "link01/candidate/image.elf"
    args.arm_input = source / "linked-arm/borrow.elf"
    args.direct = args.scatter = args.row_ticks = args.group_blank = args.reuse_channel = True
    args.dma_trace = args.poll_trace = args.overlap = True
    args.admission = "banked"
    args.palette = False
    args.cart_ticks = 1
    run(args)
