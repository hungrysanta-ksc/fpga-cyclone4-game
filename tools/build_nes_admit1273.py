# SPDX-License-Identifier: MIT
"""The source can be released while the single display journal still has an owner."""
from build_nes_receipt1271 import stage as prior,build,Path,sys

GATE="!hold_core&&!pending_export1192&&!waiting1273&&(!cold1246||native_display_mask[3])"

def stage(b):
    prior(b)
    p=b/"nes_live_joint.sv"
    s=p.read_bytes()
    for old,new in (
        ("wire lease204,pending_export1192,old_display1192;",
         "// Returning the raw rows is not a display ACK. Skip only the next\n"
         "// admission edge while the single journal still belongs to its reader.\n"
         "wire waiting1273;\nwire lease204,pending_export1192,old_display1192;"),
        (".waiting_display(),.pending_export(pending_export1192)",".waiting_display(waiting1273),.pending_export(pending_export1192)"),
        (GATE.replace("&&!waiting1273",""),GATE)):
        assert s.count(old.encode())==1
        s=s.replace(old.encode(),new.encode())
    p.write_bytes(s)

if __name__=="__main__":raise SystemExit(build(Path(sys.argv[1]),stage))
