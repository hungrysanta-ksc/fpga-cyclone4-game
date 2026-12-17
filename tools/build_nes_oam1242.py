# SPDX-License-Identifier: MIT
"""Add the OAM tail to the same DMA address stream without another RAM."""
import sys
from pathlib import Path
from build_nes_list1241 import stage as previous, build, replace


def stage(board):
    previous(board)
    path=board/"nes_port1207.sv"
    src=Path(__file__).resolve().parents[1]/"src/nes/rtl/nes_oam1242.svh"
    text=path.read_text()
    # Declare both apertures before the journal failure input.
    a=text.index(" nes_window1207 #")
    b=text.index("// SPDX",a)
    c=text.index(" // One shared write port.",b)
    path.write_text(text[:a]+text[b:c]+src.read_text()+"\n"+text[a:b]+text[c:])
    replace(path,[
        ("failed||reject||(!write_n", "failed||reject||bad_oam||premature||(!write_n"),
        ("list_index}:address[9:2]", "list_index}:oam_hit ? oam_index_read:address[9:2]"),
        ("side_select || list_hit", "side_select || list_hit || oam_hit"),
        ("primary||side_select||list_hit;", "primary||side_select||list_hit||oam_hit||oam_status;"),
        ("assign dout=list_hit", """assign dout=oam_status ? {7'd0,oam_done && ref_live} :
    oam_hit ? (ref_live ? oam_byte : 8'd0) : list_hit""")])


if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),stage))
