# SPDX-License-Identifier: MIT
"""Derive both local movement fixtures from the 1439 palace save input."""
import shutil
import sys
from unittest.mock import patch
import scene_fps1439 as prior
from test_fps1440 import WALK,MOVE,PALACE
from prepare_fps1440 import BASE

LOG=r"""local counts={}
local function watch(a,v)
 if frame<3440 then return end
 local s=emu.getState()
 if a==0x8001 then
  if (sel&7)<6 then out:write('B ',frame,' ',s['ppu.scanline'],' ',s['ppu.cycle'],' ',sel&7,' ',v,'\n') end
 elseif a==0x2007 then
  local k=s['ppu.videoRamAddr']&0x3fff
  local t=k>=8192 and 'nt' or 'chr'
  counts[t]=(counts[t] or 0)+1
  if k<8192 and s['ppu.scanline']<240 then counts.mid=(counts.mid or 0)+1 end
 elseif a==0x2005 then
  out:write('S ',frame,' ',s['ppu.scanline'],' ',s['ppu.cycle'],' ',v,'\n')
 end
end
emu.addMemoryCallback(watch,emu.callbackType.write,0x2005,0x2007)
emu.addMemoryCallback(watch,emu.callbackType.write,0x8001,0x8001)
emu.addEventCallback(function()
 if not restored then return end
 frame=frame+1
 if frame<3440 then return end
 if frame>=3568 then
  local s=emu.getState()
  out:write("N ",frame," ",s["ppu.tmpVideoRamAddr"]," ",ctrl," ",mir," ")
  for j=0,2047 do out:write(string.format("%02x",emu.read(j,m.nesNametableRam))) end
  out:write("\n")
 end
 out:write('F ',frame,' ',counts.chr or 0,' ',counts.nt or 0,' ',counts.mid or 0,' ',mask,' ',emu.read(3,m.nesSpriteRam),' ',emu.read(0,m.nesSpriteRam),'\n')
 counts={}
 if frame>=@FRAME@ then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""


def scripts():
    folder=WALK/'tests/nes-functional'
    folder.mkdir(exist_ok=True,parents=True)
    src=(PALACE/'tests/nes-functional/snap.lua').read_text()
    src=prior.change(src,'a=frame>=@DELAY@','down=frame>=3570,a=frame<3560 and frame>=@DELAY@')
    (folder/'march.lua').write_text(src)
    (folder/'walk.lua').write_text(src[:src.index('local function dump')]+LOG)


if __name__=='__main__':
    if sys.argv[1]=='mesen':
        scripts()
        prior.ref.ROOT=WALK
        for key,name,frame in [(MOVE,'march',3580),('nt','walk',3870)]:
            prior.ref.run_script(key,prior.rom('ten'),name,WALK,disable_db=True,
                HEX=prior.SAVE.read_bytes()[36:].hex(),FRAME=frame,DELAY=300,PERIOD=90,
                HKROM="false",SU="false",BLANK_NMI="false")
    else:
        assert sys.argv[1]=='baseline'
        shutil.copytree(BASE/'cool',WALK/'cool',dirs_exist_ok=True)
        original=prior.adapt
        def traced(tb):
            return prior.change(original(tb),'reg tracking=0;',"""reg tracking=0;
 always @(posedge clk)if(tracking && mem.region[3].pattern.patterns.changed)$display("WRITE %d %d %h",core.scanline,core.cycle,pa);""")
        with patch.multiple(prior,root=WALK,key=MOVE,adapt=traced):
            prior.baseline()
