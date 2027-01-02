# SPDX-License-Identifier: MIT
"""Local Mesen encounter traces. Slots, ROMs and frames never leave probes."""
from pathlib import Path
import sys, re, collections
from nes_library1458 import save,rom
import probe_surom1085 as ref
import battle1450
from prepare_cart1465 import OUT as BASE
OUT=BASE.parent/'nes-window1466'
CASES={'old':(0xf0bb7202,1,25),'attack':(0x9d406e3a,1,5),'end':(0x9d406e3a,2,1)}
def source(key):
    crc,s,g=CASES[key]
    state=save(crc,s,g).read_bytes()[36:]
    tmp=OUT/key
    d=tmp/'tests/nes-functional'
    d.mkdir(parents=True,exist_ok=True)
    ref.ROOT=tmp
    base=Path('tests/nes-functional/play1102.lua').read_text()
    if key=='old':
        src=base[:base.index(' local dq=')]+""" emu.setInput({a=frame%12<3},0)
end,emu.eventType.inputPolled)
"""+battle1450.story().replace('put(0x5203,0)','put(0x5203,bits(33,48,255))')
    else:
        import scene_fps1439 as pri
        from unittest.mock import patch
        with patch.multiple(pri,root=tmp,SAVE=save(0xe0b5fb0c,1,2),rom=lambda _:rom(0xe0b5fb0c)),patch.object(ref,'run_script'):
            pri.snapshot()
        src=(d/'snap.lua').read_text().split('local function dump')[0]
        src=src.replace('return 0x4c','return bits(1,16,255)')
        if key=='attack':src=src.replace('bits(1,0,65535)-2','bits(1,0,65535)-1')
        src=src.replace('frame>=@DELAY@ and (frame-@DELAY@)%@PERIOD@<5','frame>=60 and frame%16<4')
    return rom(crc),state,tmp,d,src
LOG=r"""
local count=0
local function watch(a,v)
 if not restored then return end
 if a==0x2007 then count=count+1;return end
 if a==0x2004 or a==0x2003 then return end
 local s=emu.getState()
 out:write('W ',frame,' ',s['ppu.scanline'],' ',s['ppu.cycle'],' ',a,' ',v,'\n')
end
emu.addMemoryCallback(watch,emu.callbackType.write,0x2000,0x2007)
emu.addMemoryCallback(watch,emu.callbackType.write,0x8001,0x8001)
emu.addMemoryCallback(watch,emu.callbackType.write,0x5100,0x5206)
emu.addEventCallback(function()
 if not restored then return end
 frame=frame+1
 out:write('N ',frame,' ',count,' ',mask,' ',ctrl,' ',emu.getState()['ppu.tmpVideoRamAddr'],'\n')
 count=0
 if frame%10==0 or frame==2 then
  local png=emu.takeScreenshot();out:write('PICTURE '..frame..' '..#png..' ',png)
 end
 if frame==@FRAME@ then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
def route(key,n):
    game,state,tmp,d,src=source(key)
    (d/'route.lua').write_text(src+LOG)
    data=ref.run_script('route',game,'route',tmp,disable_db=True,HEX=state.hex(),FRAME=n,SU='false',HKROM='false',BLANK_NMI='false')
    assert not data.startswith(b'FAIL'),data[:100]
    chunks=data.split(b'PICTURE ')
    text=chunks.pop(0)
    for ch in chunks:
        i,num,v=ch.split(b' ',2)
        (tmp/(i.decode()+'.png')).write_bytes(v[:int(num)])
        text+=v[int(num):]
    (tmp/'events.txt').write_bytes(text)
    print(key,n,flush=True)
if __name__=='__main__':route(sys.argv[1],int(sys.argv[2]))
