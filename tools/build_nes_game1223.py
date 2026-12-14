# SPDX-License-Identifier: MIT
"""Reset sprite evaluation explicitly and issue a row on directory match."""
from pathlib import Path
import sys
from build_nes_defer1222 import stage as previous, replace, build


def stage(b):
    previous(b)
    replace(b/"rtl/ppu.sv", [("if (reset) begin\n\tbegin /* secondary writer factored below */ end",
        "if (reset) begin\n\teval_count <= 2'd0; // reset at idle, before the first Y comparison")])
    # TEST already owns a registered tag, valid mask and RAM index. The
    # pixel RAM captures this address at the very edge that accepts the hit.
    replace(b/"nes_source_tile192.sv", [
        ("TEST=4,HIT=5,REPLY=6,MISS=7", "TEST=4,REPLY=6,MISS=7"),
        (" assign hit=live && state==HIT;",
         " wire found=match_key && |(entry[7:0]&bitrow);\n assign hit=live && state==TEST && fetching && found;"),
        ("else if(match_key && |(entry[7:0]&bitrow))state<=HIT;",
         "else if(found)state<=request ? REPLY : IDLE;"),
        ("       HIT:state<=request ? REPLY : IDLE;\n","")])


if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),stage))
