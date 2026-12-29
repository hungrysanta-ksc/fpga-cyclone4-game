# SPDX-License-Identifier: MIT
"""Reproduce the Korean town on a user-supplied physical checkpoint.

In the current checkout with the local inputs from 1451 and 1452:
* Run town1452.py 440 to inject the real state and apply the movement.
* Run town1452_scene.py for each frame 146..150 with the same movement.
* Use town1452_rtl.ps1 only under the existing licensed FLOAT wrapper.
* Run town1452_arm.py column ref (earlier 1451 stationary control), and
  town1452_arm.py column move (four frames from the moving Korean slot).
* Run town1452_columns.py column ref to test synthetic single-column turns
  and town1452_dirty.py column to test toggling a physical 1 KiB page.
Raw states, pins, captures and run logs remain outside the source tree.
"""
from pathlib import Path
import json,struct,sys
from zlib import crc32
from hashlib import sha256
import probe_surom1085 as ref
from jbr1451_scene import rom,OUT as JBR
from survey_jbr1446 import story as base

OUT=JBR.parents[1]/'nes-window1452/town'

def slot():
    raw=(Path.home()/'Downloads/5106b981-100000-1a-Just Breed.nsv').read_bytes()
    payload=raw[36:]
    assert len(payload)==300808 and struct.unpack('<9I',raw[:36])==(0x5353454e,1,0x5106b981,0x100000,1,300808,1,crc32(payload),crc32(raw[:32]))
    return payload

def story():
    # During very early boot the mapper has different pending interrupts.
    # Wait until the game has installed its handlers before the VBlank load.
    init=base()
    for before,after in [
        ('preroll==30','preroll==800'),('preroll>=32','preroll>=802'),
        (' put(0x5203',' put(0x4015,0);emu.read(0x4015,m.nesMemory);emu.read(0x5204,m.nesMemory);put(0x5203'),
        ('12040','265992'),('9992','263944'),('14088,8192','268040,32768'),
        ('m.nesSpriteRam,520,256','m.nesSpriteRam,520,256},{m.nesChrRam,1800,262144'),
        ('bits(35,48,1)*4','bits(33,59,3)')]:
        assert before in init
        init=init.replace(before,after)
    return init

def inputs():
    return '''
emu.addEventCallback(function()
 if not restored then return end
 emu.setInput({up=frame>=8 and frame<124,left=frame>=124 and frame<220,down=frame>=220 and frame<336,right=frame>=336},0)
end,emu.eventType.inputPolled)
'''

def run(n):
    ref.ROOT=OUT
    d=OUT/'tests/nes-functional';d.mkdir(exist_ok=True,parents=True)
    control="""local out=assert(io.open(@OUT@,"wb"))
"""+story()+"""
local frame=0
local function event(a,v)
 if not restored then return end
 if a==0x5203 or a==0x5204 then if frame>4 then return end end
 if a>=0x2000 and a<0x4000 then
   a=0x2000+(a%8)
   if a==0x2004 then return end
 end
 local s=emu.getState()
 local row=s['ppu.scanline']
 if a==0x2007 then a=0x10000+(s['ppu.videoRamAddr']&0x3fff) end
 out:write(string.format('%d %d %d %04x %02x\\n',frame,row,s['ppu.cycle'],a,v))
end
emu.addMemoryCallback(event,emu.callbackType.write,0x2000,0x3fff)
emu.addMemoryCallback(event,emu.callbackType.write,0x5000,0x5206)
"""+inputs()+"""
emu.addEventCallback(function()
 if not restored then return end
 frame=frame+1
 if frame==1 or frame%30==0 then
   local png=emu.takeScreenshot();out:write('PICTURE '..frame..' '..#png..' ',png)
 end
 if frame==@N@ then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    (d/'town.lua').write_text(control)
    raw=ref.run_script('town'+str(n),rom('jbk'),'town',OUT,disable_db=True,HEX=slot().hex(),N=n)
    assert not raw.startswith(b'FAIL'),raw[:150]
    entries=raw.split(b'PICTURE ')
    text=entries.pop(0)
    for v in entries:
        i,n,d=v.split(b' ',2)
        (OUT/(i.decode()+'.png')).write_bytes(d[:int(n)])
        text+=d[int(n):]
    (OUT/'events.txt').write_bytes(text)
    analyze(text)

def analyze(text):
    entries=[row.split() for row in text.decode().splitlines()]
    split={int(f) for f,y,x,a,v in entries if 0<=int(y)<240 and a=='2005'}
    writes=[(int(f),int(a,16)) for f,y,d,a,v in entries if 65536<=int(a,16)<73728]
    total=1+max(int(e[0]) for e in entries)
    points={str(i):''.join(v for f,y,d,a,v in entries if int(f)==i and a=='2005') for i in (20,120,140,200,360,420) if i<total}
    facts=dict(frames=total,slot=sha256(slot()).hexdigest(),scroll_points=points,active_scroll_frames=len(split),chr_writes=len(writes))
    print(facts)
    (OUT/'route.json').write_text(json.dumps(facts,indent=2)+'\n')
    return facts

if __name__=='__main__':run(int(sys.argv[1]) if len(sys.argv)>1 else 440)
