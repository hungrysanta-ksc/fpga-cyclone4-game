# SPDX-License-Identifier: MIT
"""Use the accepted CHR query as the first directory address after seal."""
from pathlib import Path
import sys
from build_nes_rows1227 import stage as previous, replace, build


def stage(board):
    previous(board)
    # No substitution while filling or clearing. A collision still takes
    # the registered linear-probe path. TEST checks tag AND row validity.
    replace(board/"nes_source_tile192.sv", [
        ("   entry<=dir[pos];",
         "   entry<=dir[(state==IDLE && closed) ? query_addr[11:4] : pos];"),
        ("state<=closed && (ticket!=generation || query_addr[3]) ? MISS : INDEX;",
         "state<=!closed ? INDEX : (ticket!=generation || query_addr[3]) ? MISS : TEST;")])


if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),stage))
