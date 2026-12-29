# SPDX-License-Identifier: MIT
"""Exercise user JBR save in Mesen, updating the input while retaining mapper state."""
from prepare_cart1445 import rom,OUT as BASE
from pathlib import Path
from zlib import crc32
import struct
import probe_surom1085 as ref

OUT=BASE.parent/'nes-window1446/jbr'
def slot():
    raw=(Path.home()/'Downloads/4b69c694-c0000-1a-Just Breed.nsv').read_bytes()
    payload=raw[36:]
    assert len(payload)==22280 and struct.unpack('<9I',raw[:36])==(0x5353454e,1,0x4b69c694,0xc0000,1,22280,1,crc32(payload),crc32(raw[:32]))
    return payload

def story():
    init=Path(__file__).with_name('survey_slot_cart1426.lua').read_text()
    init=init.replace('11024','12040').replace('8976','9992').replace('13072','14088')
    init=init[:init.index(' local regs=')]+"""
 put(0x5100,3);put(0x5101,3);put(0x5102,bits(33,2,3));put(0x5103,bits(33,4,3));put(0x5105,68)
 put(0x5104,2)
 for i=0,1023 do put(0x5c00+i,data:byte(777+i)) end
 put(0x5104,bits(35,52,3));put(0x5113,bits(35,48,1)*4)
 for i=0,3 do put(0x5114+i,bits(33,16+8*i,255)) end
 for i=0,7 do put(0x5120+i,bits(34,8*i,255)) end
 put(0x5203,bits(35,56,255));put(0x5204,bits(36,1,1)*128)
"""+init[init.index(' put(0x4017'):]
    init=init[:init.index(" s['mapper.irqCounter']")]+init[init.index(' local pc='):]
    return init

def run():
    ref.ROOT=OUT
    d=OUT/'tests/nes-functional';d.mkdir(exist_ok=True,parents=True)
    control="""local out=assert(io.open(@OUT@,"wb"))
"""+story()+"""
local frame=0
local function event(a,v)
 if not restored then return end
 if a>=0x2000 and a<0x4000 then
   a=0x2000+(a%8)
   if a==0x2007 or a==0x2004 then return end
 end
 local s=emu.getState()
 local row=s['ppu.scanline']
 out:write(string.format('%d %d %d %04x %02x\\n',frame,row,s['ppu.cycle'],a,v))
end
emu.addMemoryCallback(event,emu.callbackType.write,0x2000,0x3fff)
emu.addMemoryCallback(event,emu.callbackType.write,0x5000,0x5206)
emu.addMemoryCallback(event,emu.callbackType.write,0x5c00,0x5fff)
emu.addEventCallback(function()
 if not restored then return end
 emu.setInput({a=frame>=320 and frame<1800 and frame%12<6,up=frame>=1800 and frame<2070,left=frame>=2070 and frame%200>=100,right=frame>=2070 and frame%200<100},0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 if not restored then return end
 frame=frame+1
 if frame==1 or frame%60==0 then
   local png=emu.takeScreenshot();out:write('PICTURE '..frame..' '..#png..' ',png)
 end
 if frame==2640 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    (d/'jbr.lua').write_text(control)
    payload=slot()
    raw=ref.run_script('route',rom('jbr'),'jbr',OUT,disable_db=True,HEX=payload.hex(),FOLDER=OUT.as_posix())
    assert not raw.startswith(b'FAIL'),raw[:150]
    entries=raw.split(b'PICTURE ')
    text=entries.pop(0)
    for v in entries:
        i,n,d=v.split(b' ',2)
        (OUT/(i.decode()+'.png')).write_bytes(d[:int(n)])
        text+=d[int(n):]
    (OUT/'events.txt').write_bytes(text)
    entries=[row.split() for row in text.decode().splitlines()]
    split={int(f) for f,y,x,a,v in entries if 0<=int(y)<240 and a=='2005'}
    active=[f for f,y,x,a,v in entries if 0<=int(y)<240 and '5114'<=a<='5117']
    print('frames=2640 active PRG writes=',len(active),' active scroll frames=',len(split))
if __name__=='__main__':run()
