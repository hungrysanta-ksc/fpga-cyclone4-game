# SPDX-License-Identifier: MIT
"""Time the shared port using both the new driver and the post-migration CPU."""
import json,sys,runpy
from pathlib import Path
import test_nes_list1241 as prior
from bridge_nes_resume1247 import install,cart,contents

def issue(mode,lead):
    pins=json.loads((W/"link-pins.json").read_text())[f"{mode}{lead}"]["pins"]
    return {int(k):v for k,v in pins.items()}

if __name__=="__main__":
    W=Path("../probes/nes-window1247")
    prior.predict=issue
    board=Path(sys.argv[3])
    prior.prepare(W.parent/"nes-window1246/fit02/inputs",board)
    rom=install(cart(contents(board)))
    data=rom[:0x13c0]+rom[0x7fc0:]+rom[0x1400:0x1c00]+rom[0x2000:0x2800]
    assert cart(data)==rom
    (board/"sink-program.hex").write_bytes(("".join(data[i::1024][::-1].hex()+"\n" for i in range(1024))).encode())
    runpy.run_module("test_nes_oam1242",run_name="__main__")
