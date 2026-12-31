# SPDX-License-Identifier: MIT
"""Replay a field battle from each existing slot via Mesen. Local traces only."""
import sys

from pathlib import Path
import probe_surom1085 as ref
from nes_library1458 import save,rom
from prepare_cart1465 import OUT
import battle1450 as b
tmp=OUT/'encounter'
ref.ROOT=tmp
d=tmp/'tests/nes-functional'
d.mkdir(parents=True,exist_ok=True)
key=sys.argv[1]
assert key in ('old','rev')
if key=='old':
 crc=0xf0bb7202
 state=save(crc,1,4).read_bytes()[36:]
 src=Path('tests/nes-functional/play1102.lua').read_text()
 src=src[:src.index(' local dq=')]+"""
 local t=frame%240
 emu.setInput({right=t<60,down=t>=60 and t<120,left=t>=120 and t<180,up=t>=180},0)
end,emu.eventType.inputPolled)
"""+b.story()
 final=720
else:
 import scene_fps1439 as pri
 crc=0xe0b5fb0c
 pri.SAVE=save(crc,1,2)
 state=pri.SAVE.read_bytes()[36:]
 pri.root=tmp
 pri.rom=lambda name:rom(crc)
 orig=ref.run_script
 ref.run_script=lambda *a,**k:None
 pri.snapshot()
 ref.run_script=orig
 src=(d/'snap.lua').read_text().split('local function dump')[0]
 src=src.replace('{a=frame>=@DELAY@ and (frame-@DELAY@)%@PERIOD@<5}',"""(frame<3560 and {a=frame>=300 and (frame-300)%90<5} or {down=frame>=3570 and frame<4180 or frame>=4800 and frame<5600 or frame>=6470 and frame<6640 or frame>=6824 and frame<7550,b=frame>=6400 and frame<6470 and frame%15<4,right=frame>=6640 and frame<6824 or frame>=7550 and frame%180<90,left=frame>=7550 and frame%180>=90,a=frame>=4200 and (frame<4980 or frame>=5600 and frame<6400) and (frame-4200)%90<5})""")
 final=9260
src+="""
emu.addMemoryCallback(function(a,v)
 if restored then out:write('W ',frame,' ',emu.getState()['ppu.scanline'],' ',v,'\\n') end
end,emu.callbackType.write,0x2001,0x2001)
emu.addEventCallback(function()
 if not restored then return end
 frame=frame+1
 if frame<@FIRST@ then return end
 local pix,sum=emu.getScreenBuffer(),0
 for i=2048,59391,32 do
   local p=pix[i]
   sum=sum+((p>>16)&255)+((p>>8)&255)+(p&255)
 end
 out:write(string.format('%d %02x %d ',frame,mask,sum//5376))
 for i=0,31 do out:write(string.format('%02x',emu.read(i,m.nesPaletteRam))) end
 out:write(string.char(10))
 if frame==@FRAME@ then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
(d/(key+'.lua')).write_text(src)
data=ref.run_script(key,rom(crc),key,tmp,disable_db=True,HEX=state.hex(),FIRST=1 if key=="old" else 6350,FRAME=final,SU='false',HKROM='false',BLANK_NMI='false')
rows=[a.split() for a in data.decode().splitlines() if not a.startswith('W ')]
first=243 if key=='old' else 7968
flash=[(int(v,16),int(y)) for f,v,y,pal in rows if first<=int(f)<first+30]
assert len(flash)==30 and all(m==(30 if i%2 else 6) and (y>0)==bool(i%2) for i,(m,y) in enumerate(flash))
print(key,first,len(flash),'alternating -> 2:1 edges',*[sum(a[0]!=b[0] for a,b in zip(flash[i::2],flash[i+2::2])) for i in range(2)])
