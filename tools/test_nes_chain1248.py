# SPDX-License-Identifier: MIT
"""Post-reentry, with the two cold banks already established."""
from pathlib import Path
import sys,runpy,json
import test_nes_list1241 as prior
from bridge_nes_resume1247 import contents,cart
W=Path("../probes/nes-window1248")

def issue(mode,lead):
    pins=json.loads((W/"link-pins.json").read_text())[f"{mode}{lead}"]["pins"]
    return {int(k):v for k,v in pins.items()}

def warm(board):
    s=existing(board)
    return prior.tb.patch(s,("nes_native_frame201 frame(",
       "nes_native_frame201 frame(.cold_commit(1'b0),.rebuilding(1'b0),.proof_valid(1'b0),.cold_owner(16'd0),.proof_offset(12'd0),.proof_byte(8'd0),"))

if __name__=="__main__":
    import shutil
    state=W/"state02"
    if not state.exists():shutil.copytree(W.parent/"nes-window1247/state02",state)
    prior.predict=issue
    existing=prior.bench
    prior.bench=warm
    board=Path(sys.argv[3])
    prior.prepare(W/"fit02/inputs",board)
    assert cart(contents(board))==cart(contents(W.parent/"nes-window1247/pre02"))
    runpy.run_module("test_nes_oam1242",run_name="__main__")
