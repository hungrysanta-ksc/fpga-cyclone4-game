# SPDX-License-Identifier: MIT
"""Bind the SMB3 256+128 KiB board to the browser ID and seed both banks on power up."""
from build_nes_edge1262 import build,Path,sys
from replay_nes_phase1263 import BASE
import shutil

def base(b):
    shutil.copytree(BASE[1262]/"fit01/inputs",b)
    for name,old,new,n in (
        # Gate only capture admission. Never truncate an active frame.
        ("nes_live_joint.sv",b"cycle!=257 || (!hold_core&&!pending_export1192)",
            b"cycle!=257 || (!hold_core&&!pending_export1192&&(!cold1246||native_display_mask[3]))",1),
        ("nes_rom_spi.sv",b"snapshot<={8'h97,flags",b"snapshot<={8'h95,flags",2),
        ("nes_live_joint.sv",b"if(reset)begin abandoned<=0;cold<=0;end",
                             b"if(reset)begin abandoned<=0;cold<=1;end",1)):
        file=b/name
        s=file.read_bytes()
        assert s.count(old)==n
        file.write_bytes(s.replace(old,new))

def stage(b):
    base(b)
    # A single scroll update can split the two plane reads of a cell.
    # Keep the observed 256 pixels for that row. The ordinary path cannot
    # encode per-cell fine Y in its one scroll word per line.
    p=b/"nes_native_compact181.sv"
    old=b"assign row_needs_patch=row_bad ||"
    s=p.read_bytes()
    assert s.count(old)==1
    p.write_bytes(s.replace(old,b"assign row_needs_patch=(exception_count!=exception_base) || row_bad ||"))

if __name__=="__main__":raise SystemExit(build(Path(sys.argv[1]),stage))
