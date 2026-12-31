# SPDX-License-Identifier: MIT
"""Replay the saved first-boss transition, track rendered luma, masks and palette."""
from prepare_cart1464 import OUT
from nes_library1458 import paths, header, rom
from pathlib import Path
import probe_surom1085 as ref
import sys

def trace(key):
    ref.ROOT=OUT
    scripts=OUT/'tests/nes-functional'
    scripts.mkdir(exist_ok=True,parents=True)
    save=next(p for p in paths('.nsv') if header(p)==(0x7e762cf6,1048576,1,2)).read_bytes()
    ff=rom(key)
    assert save[44:47]==bytes.fromhex('47ff4c') and ff.read_bytes()[16+0xfff45:16+0xfff48]==bytes.fromhex('4c45ff')
    src=Path('tests/nes-functional/play1102.lua').read_text()
    src=src[:src.index(' local dq=')]+""" emu.setInput({a=frame>5 and frame%20<5},0)
end,emu.eventType.inputPolled)
"""
    init=Path('tools/survey_slot_cart1426.lua').read_text()
    init=init.replace('11024','12040').replace('8976','9992').replace('13072','14088').replace('8192','32768').replace('{m.nesInternalRam','{m.nesChrRam,1800,8192},{m.nesInternalRam')
    old=Path('tools/boss_fps1442.py').read_text()
    init=init[:init.index(' local regs=')]+old[old.index(' put(0x5100'):old.index('"""+init[')]+init[init.index(' put(0x4017'):]
    import re
    init=re.sub(r" s\['mapper.*\n",'',init).replace('assert(elapsed<=24)','assert(elapsed<=1200)').replace('preroll==30','preroll==25')
    src+=init+"""
emu.addEventCallback(function()
 if not restored then return end
 frame=frame+1
 local pix,sum,white,black=emu.getScreenBuffer(),0,0,0
 for i=2048,59391,4 do
   local p=pix[i]
   local v=((p>>16)&255)+((p>>8)&255)+(p&255)
   sum=sum+v
   if v>690 then white=white+1 end
   if v<40 then black=black+1 end
 end
 out:write(string.format('%d %02x %d %d %d ',frame,mask,sum//43008,white,black))
 for i=0,31 do out:write(string.format('%02x',emu.read(i,m.nesPaletteRam))) end
 out:write(string.char(10))
 if frame==420 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    (scripts/'flash.lua').write_text(src)
    data=ref.run_script(f'flash{key:x}',ff,'flash',OUT,disable_db=True,HEX=save[36:].hex(),SU='false',HKROM='false')
    assert len(data.splitlines())==420,data[:30]

if __name__=='__main__':
    for key in (0xcb387002,0x3b0f3aa5):trace(key)
