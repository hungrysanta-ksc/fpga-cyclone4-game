# SPDX-License-Identifier: MIT
"""Drain seven further immutable row groups before the count declaration."""
import sys
from pathlib import Path
from build_nes_issue1229 import stage as previous,build


def stage(board):
    previous(board)
    # Retain the final group after COUNTS so the receiver enters row
    # mode normally. Only warm, omitted maps can prefix this stream.
    path=board/"nes_native_export203.sv"
    text=path.read_text()
    assert text.count("160")==5
    path.write_text(text.replace("160","216"))


if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),stage))
