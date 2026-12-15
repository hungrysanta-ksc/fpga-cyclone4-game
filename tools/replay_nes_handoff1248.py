# SPDX-License-Identifier: MIT
"""Replay Mesen's changeover using the ROM in the fitted inputs and verified bus."""
from pathlib import Path
import sys,runpy,tempfile,shutil
import return_nes_resume1247 as prev
from bridge_nes_resume1247 import contents,cart,install

W=Path("../probes/nes-window1248")
def replay(transform=lambda image:image):
    board=W/"fit02/inputs"
    rom=transform(cart(contents(board)))
    def same(image):
        image=transform(install(image))
        assert image==rom
        return image
    prev.install=same
    prev.board.normal=prev.migration
    sys.argv.extend(["--double","--oam-tail","--keys","--source-beats","--resident",str(W.parent/"nes-window1246/fit02/inputs")])
    packets=(W/"bus02/egress.tsv").read_text().splitlines()
    assert packets==(W/"test08/arrivals.tsv").read_text().splitlines()
    for lead in (6,24):
        wd=prev.W/f"cpu07/stop-{lead}"
        assert packets[:97]==(wd/"arrivals.tsv").read_text().splitlines()[:97]
        assert bytes.fromhex(packets[97])==(wd/"queue.bin").read_bytes()[8:45]
    with tempfile.TemporaryDirectory() as tmp:
        prev.audit=Path(tmp)
        try:runpy.run_module("replay_nes_list1240",run_name="__main__")
        finally:
            for f in prev.audit.glob("switch-*.log"):shutil.copy(f,Path(sys.argv[1])/f.name)

if __name__=="__main__":
    replay()
