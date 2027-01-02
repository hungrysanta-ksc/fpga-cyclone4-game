# SPDX-License-Identifier: MIT
"""Mesen 2. Use the USA game's scene menu and a fixed controller sequence.
Run without args for the existing traces or pass one or more scene indices.
"""
import json
from pathlib import Path
import statistics
import sys
from unittest.mock import patch

from arm_fps1490 import OUT
from nes_library1458 import rom
import probe_surom1085 as probe

ROOT = OUT/'stage-survey'
SCENES = 'BEACH OCEAN BATTLESHIP BRIDGE N.Y. PLATFORM SEWER SEWER2 TECHNOD. TECHNOD.2 BUILDING ROOF SPACESHIP SPACESHIP2 SPACESHIP3'.split()
LUA = r'''
local f=assert(io.open(@OUT@,"wb"))
local results={}
local n=0
local code={"up","up","down","down","left","right","left","right","a","b","start"}
local scene=@SCENE@
emu.addEventCallback(function()
 local pad={}
 local t=n-450
 if t>=0 and t%8<3 and code[1+(t//8)] then pad[code[1+(t//8)]]=true end
 if (n>=410 and n<416) or (n>=705 and n<711) then pad.start=true end
 if n>=960 and n<960+(scene-1)*10 and (n-960)%10<3 then pad.right=true end
 if n>=1200 and n<1240 and n%10<3 then pad.down=true end
 if n>=1260 and n<1265 then pad.start=true end
 if scene==1 and n>=1570 and n<1575 then pad.start=true end
 if n>=1310 then pad.right=true pad.b=(n%10)<4 end
 emu.setInput(pad,0)
end,emu.eventType.inputPolled)

local mem=emu.memType.nesSpriteRam
local mid,ww,all,uniq,prev=0,0,0,{},nil
local lastxy={}
emu.addMemoryCallback(function(a,v)
 if n<1270 then return end
 if a==0x2007 then ww=ww+1 return end
 if a~=0x2005 and a~=0x2006 and a~=0x2000 then return end
 local l=emu.getState()['ppu.scanline']
 if l>=8 and l<232 then
  if not uniq[l] then mid=mid+1 uniq[l]=true end
  all=all+1
 end
end,emu.callbackType.write,0x2000,0x2007)
emu.addEventCallback(function()

 if n>=1270 then
  local b=emu.getScreenBuffer()
  local diff,contrast,hud=0,0,0
  for i=2050,59392,5 do
   if prev and prev[i]~=b[i] then diff=diff+1 end
   if b[i]~=b[2050] then contrast=contrast+1 end
   if i>=256*200 and i%256<96 and b[i]~=b[256*200+1] then hud=hud+1 end
  end
  local sprites,moved=0,0
  local lines={}
  for i=0,255,4 do
   local y=emu.read(i,mem)
   local x=emu.read(i+3,mem)
   local xy=y<232 and y*256+x or -1
   if y<232 then
    sprites=sprites+1
    for l=y+1,math.min(232,y+8) do lines[l]=(lines[l] or 0)+1 end
   end
   if xy~=lastxy[i] then moved=moved+1 end
   lastxy[i]=xy
  end
  local peak=0
  for _,v in pairs(lines) do peak=math.max(peak,v) end
  table.insert(results,table.concat({n,mid,all,ww,sprites,moved,peak,diff,contrast,hud},' '))
  prev=b
  mid,ww,all,uniq=0,0,0,{}
 end
 n=n+1
 if n>=@END@ then f:write(table.concat(results,'\n')) f:close() emu.stop(0) end
end,emu.eventType.endFrame)
'''


def capture(i):
    assert 1 <= i <= len(SCENES)
    key = f's{i}'
    scripts = ROOT/'tests/nes-functional'
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts/f'{key}.lua').write_text(LUA, encoding='ascii')
    with patch.object(probe, 'ROOT', ROOT):
        data = probe.run_script(key, rom(0xdbb3bc30), key, ROOT, SCENE=i, END=3600 if i == 1 else 2940)
    (ROOT/f'{key}.txt').write_bytes(data)


def report(i):
    t = [list(map(int, r.split())) for r in (ROOT/f's{i}.txt').read_text().splitlines()]
    assert len(t) == (3600 if i == 1 else 2940) - 1270
    assert all(len(row) == 10 and row[0] == 1270+j for j, row in enumerate(t))
    # Leo HUD signature. Exclude the reveal and walk-in. This does not
    # identify or measure sd2snes presentation or prove a timing fault.
    start = next(j for j, x in enumerate(t) if 150 <= x[-1] <= 235 and x[4] >= 8
                 and x[1] < 30 and all(145 <= y[-1] <= 250 for y in t[j:j+40]))
    a = t[start+225:start+825]
    assert len(a) == 600 and all(145 <= r[-1] <= 250 for r in a)

    def avg(col):
        return round(statistics.mean(x[col] for x in a), 2)

    return dict(scene=SCENES[i-1], first=a[0][0], last=a[-1][0], midlines=avg(1),
                register_writes=avg(2), data_writes=avg(3), oam=avg(4),
                oam_max=max(r[4] for r in a), changed_samples=avg(7))


if __name__ == '__main__':
    for arg in sys.argv[1:]:
        capture(int(arg))
    if len(sys.argv) == 1:
        rows = [report(i) for i in range(1, 16)]
        for r in rows:
            print(*r.values())
        (ROOT/'results.json').write_text(json.dumps(rows, indent=2)+'\n', encoding='ascii', newline='\n')
