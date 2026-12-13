# SPDX-License-Identifier: MIT
"""Pin comparison to 1213 final input, including early abort and full queue."""
import sys
from pathlib import Path
from test_nes_cells1213 import wire,check
from test_nes_window1207 import P
from test_nes_compact1213 import replace


def paired_codec(wd):
    wire(wd,True)
    old=P/"nes-window1213/fit03/inputs"
    codec=(old/"nes_geometry_sender653.sv").read_text()
    spi=(old/"nes_native_spi165.sv").read_text()
    (wd/"old.sv").write_text((codec+"\n"+spi).replace("nes_geometry_sender653","baseline_codec")
                             .replace("nes_native_spi165","nes_spi1211_reference"))
    replace(wd/"borrow1212_tb.sv",[
        # 1213 already takes a compact word. Rebuild it independently
        # from the original stimulus (the end bit used to be bit 63).
        ("host_valid,ready_old,expected[popped]",
         "host_valid,ready_old,expected[popped][95:93]==0 ? "
         "{79'd0,expected[popped][63],expected[popped][15:0]} : expected[popped]"),
        ("d=new_at-old_at;", """d=new_at-old_at;
      if(d!=-2*spi.public_size)$fatal(1,"rescan cost %d %d",d,spi.public_size);"""),
        ("// Non-empty partial map", """// STOP in the new on-write CRC path. No old prefix,
     // length or CRC may remain after the common reset.
     restart();header();
     push({3'd0,G,13'd0,1'b1,47'd0,16'h2546});
     wait(spi.wire_write && spi.used==17);restart();
     series(81,1);
     // Non-empty partial map""")
    ])


if __name__=="__main__":
    check(*map(Path,sys.argv[1:]),augment=paired_codec)
