# SPDX-License-Identifier: MIT
"""Exercise the short DMA pair and revoke its permit on a real $606e miss."""
from pathlib import Path
import runpy
import shutil
import sys
import tempfile
from replay_nes_gap1228 import replay

PROBE="""
local attempts,beam,strobed
emu.addMemoryCallback(function()
 if attempts and attempts>0 and not strobed then beam=beam+1 end
end,emu.callbackType.read,0x2137,0x2137)
emu.addMemoryCallback(function(_,value)
 if value==16 and not strobed then strobed=true end
end,emu.callbackType.write,0x420b,0x420b)
"""


def test():
    cpu=replay.receiver.cpu
    root=cpu.BENCH.parent
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        for name in ("residency1205.lua","dma_timeline1191.lua"):
            shutil.copy(root/name,wd)
        # Delay the input fixture itself, keeping the DMA auditor's
        # expected and emulated clocks identical for each starting phase.
        class Late(replay.receiver.Local):
            def prepare(self,pages,side,times):
                result=super().prepare(pages,side,times)
                path=Path(sys.argv[1]).parent/"combined"/"cpu01"/f"s1-p{self.lead}-c1"/"polls.txt"
                row=list(map(int,path.read_text().splitlines()[-1].split()))
                assert row[0]==975 and row[5]==-1
                result[2][975][1]=row[6]+7400
                return result
        replay.receiver.Local=Late
        text=(root/"map_side1183.lua").read_text()
        def patch(before,after):
            nonlocal text
            assert text.count(before)==1
            text=text.replace(before,after)
        patch("local palette,oam",PROBE+"local palette,oam")
        patch("  g=gen;", "  attempts=0;beam=0;strobed=false;g=gen;")
        patch("return emu.getState().masterClock-start>=ready", """
 attempts=attempts+1

 if g==974 and attempts==1 then return 0 end
 return emu.getState().masterClock-start>=ready""")
        patch("  assert(not first_visible", """
  if g==973 then assert(strobed and attempts==1 and beam==0,"missed early permit") end
  if g==974 then assert(strobed and attempts==2 and beam==1,"permit reused after miss") end
  if g==975 then assert(strobed and attempts>2 and beam==1,"late permit") end
  assert(not first_visible""")
        (wd/"map_side1183.lua").write_text(text)
        cpu.BENCH=wd/cpu.BENCH.name
        sys.argv.extend(["--compact","--permit"])
        runpy.run_module("replay_nes_rows1238",run_name="__main__")


if __name__=="__main__":
    test()
