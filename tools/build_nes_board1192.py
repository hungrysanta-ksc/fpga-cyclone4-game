# SPDX-License-Identifier: MIT
"""Map the row spool onto a M9K exchanged with the smaller tile mask table."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile
from build_nes_verify1183 import QUARTUS, replace


def stage(source, destination, lease=True,snapshots=False,collector=False):
    shutil.copytree(source, destination)
    replace(destination/"nes_row_spool1189.sv", [
        ("reg [15:0] row[0:32];", '(* ramstyle="M9K, no_rw_check" *) reg [15:0] row[0:32];')])
    replace(destination/"nes_plan_batch206.sv", [
        ('(* ramstyle="M9K, no_rw_check" *) reg [13:0] alternate[0:7];',
         '(* ramstyle="logic" *) reg [13:0] alternate[0:7];')])
    if lease:
        from lease_nes1192 import stage_lease
        stage_lease(destination)
    if snapshots:
        from snapshot_nes1192 import stage_snapshot
        stage_snapshot(destination)
    if collector:
        from lease_nes1192 import stage_collector1192
        stage_collector1192(destination)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("source",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("--control",action="store_true",help="Keep the original 1191 display lease for comparison")
    parser.add_argument("--snapshots",action="store_true",help="Retain two capture generations on the host clock")
    parser.add_argument("--collector",action="store_true",help="Enable independent capture while the preceding reader drains")
    args=parser.parse_args()
    args.out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="board1192-") as temp:
        board=Path(temp)/"board"
        stage(args.source,board,lease=not args.control,snapshots=args.snapshots,collector=args.collector)
        shutil.copytree(board,args.out/"inputs")
        with (args.out/"compile.log").open("wb") as log:
            rc=subprocess.run([QUARTUS/"quartus_sh.exe","--flow","compile","board"],
                              cwd=board,stdout=log,stderr=subprocess.STDOUT).returncode
        if (board/"output_files").is_dir():
            shutil.copytree(board/"output_files",args.out/"output_files")
        raise SystemExit(rc)
