# SPDX-License-Identifier: MIT
"""Execute 69 continuous screens at the retail 65816 ready-poll cadence."""
import argparse
import shutil
import tempfile
from pathlib import Path

from measure_nes_aperture1164 import ROOT
from replay_nes_lease1185 import run


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--compact-list", action="store_true")
    parser.add_argument("--mesen", type=Path, required=True)
    parser.add_argument("--series", type=Path, required=True,
                        help="Selected RTL journal, durations and source returns")
    parser.add_argument("--capture-profile", type=Path,
                        help="Measured per-block offers relative to capture end; d1.hex lies beside this file")
    parser.add_argument("--ready-profile", type=Path, help="D2-to-next-offer service measured with a backlog")
    parser.add_argument("--one-line-lag", action="store_true",
                        help="Delay only pre-seal D0 offers up to one raw NES scanline")
    parser.add_argument("--arm-input", type=Path, required=True)
    parser.add_argument("--production-elf", type=Path, required=True)
    parser.add_argument("--fixed-captures", type=Path)
    parser.add_argument("--fixed-floor", action="store_true",
                        help="If a historical opportunity is too early, rendezvous at the next mutually legal one")
    parser.add_argument("--pair-dir", type=Path)
    parser.add_argument("--pair-role", type=int, choices=(0, 1, 2), default=0)
    parser.add_argument("--pair-count", type=int, choices=(2,3), default=2)
    parser.add_argument("--mode", choices=("ok", "stopside"), default="ok")
    parser.add_argument("--bridge",type=Path,help="Run the joined M4 output ELF at receiver consumption")
    parser.add_argument("--planner-reference",type=Path,help="Checked plan and E1 byte streams")
    parser.add_argument("--phase", type=int, choices=(1,2), help="Run just one phase into an empty phase directory")
    args = parser.parse_args()
    if args.bridge and not args.planner_reference:parser.error("--bridge requires --planner-reference")
    args.scan = args.series.resolve()
    args.input_returns = args.scan / "returns0.txt"
    args.ready_profile = args.ready_profile or args.scan / "blocks0.txt"
    # Charge the complete baseline source-read time again on each STOP reacquisition.
    if args.capture_profile:
        args.cold_returns = ROOT.parent / "probes/nes-board1193/series03/returns0.txt"
    args.direct = args.scatter = args.row_ticks = args.group_blank = args.reuse_channel = True
    args.overlap = args.dma_trace = args.poll_trace = args.boot_lead_only = args.visible_budget = True
    args.admission = "banked"
    args.reentry_clocks = 1080
    args.palette = False
    args.cart_ticks = 1
    if not args.one_line_lag:
        run(args)
    else:
        if not args.capture_profile:
            parser.error("One-line uncertainty requires a capture profile")
        # Bound the placement of dots within a committed replay row. A block
        # already ready before the seal never becomes a post-seal offer.
        with tempfile.TemporaryDirectory(prefix="nes1194-line-") as temp:
            old = args.capture_profile
            args.capture_profile = Path(temp) / old.name
            with args.capture_profile.open("w") as out:
                for row in old.read_text().splitlines():
                    gen, index, tick = map(int, row.split())
                    shifted = min(0, tick + 1364) if tick < 0 else tick
                    out.write(f"{gen} {index} {shifted}\n")
            shutil.copyfile(old.parent / "d1.hex", Path(temp) / "d1.hex")
            run(args)
