# SPDX-License-Identifier: MIT
"""Drive two START fields in Mesen to leave PAUSE. Save the active HUD NMI context."""
from scenes1458 import OUT,state,GAME,cat
from unittest.mock import patch
from test_cart1102 import seed
import probe_surom1085 as ref
import json,sys


def reference():
    lua=(ref.ROOT/'tests/nes-functional/star1108.lua').read_text().split('local initialized=false')[0]
    lua=lua.replace('65535)-1','65535)-2').replace('0x2001,0,','0x2001,bits(5,5,255),')
    lua="""local src=(@SLOT@):gsub("..",function(pair)return string.char(tonumber(pair,16))end)
local log=assert(io.open(@OUT@,"wb"))
local m=emu.memType
"""+lua+r'''
local pending=false
local field=-1
local sel=bits(33,10,3)*64+bits(33,7,7)
local mir,ram=1-bits(33,12,1),bits(33,31,1)*128+bits(33,35,1)*64
local latch,irq=bits(33,15,255),bits(33,13,1)
local ctrl,mask=0,0
local regs={2*bits(33,39,255),2*bits(33,47,255),bits(33,55,255),bits(34,0,255),bits(34,8,255),bits(34,16,255),bits(34,24,63),bits(34,30,63)}
local snap
local function dump(kind,n)
 local row={}
 for i=0,n-1 do row[#row+1]=string.char(emu.read(i,kind)) end
 return table.concat(row)
end
emu.addMemoryCallback(function(a,v)
 if field<0 then return end
 a=a&0xe001
 if a==0x8000 then sel=v elseif a==0x8001 then regs[(sel&7)+1]=v elseif a==0xa000 then mir=v&1 elseif a==0xa001 then ram=v
 elseif a==0xc000 then latch=v elseif a==0xe000 then irq=0 elseif a==0xe001 then irq=1 end
end,emu.callbackType.write,0x8000,0xffff)
emu.addMemoryCallback(function(a,v)
 if (a&7)==0 then ctrl=v elseif (a&7)==1 then mask=v end
end,emu.callbackType.write,0x2000,0x3fff)
emu.addMemoryCallback(function(a)
 if pending then pending=false;local ok,err=pcall(init);if not ok then log:write(err);log:close();emu.stop(1);return end;field=0;return bits(1,16,255) end
 if field~=59 or a~=0xfccd then return end
 local s=emu.getState()
 if s['ppu.scanline']<240 then return end
 local meta=table.concat({field,a,s['cpu.sp'],s['cpu.ps'],s['cpu.a'],s['cpu.x'],s['cpu.y'],
  ctrl,mask,sel,mir,ram,latch,irq,0,s['ppu.videoRamAddr'],s['ppu.tmpVideoRamAddr'],
  s['ppu.scanline'],s['ppu.cycle'],table.unpack(regs)},' ')..'\n'
 snap=meta..dump(m.nesInternalRam,2048)..dump(m.nesNametableRam,2048)..dump(m.nesSpriteRam,256)..dump(m.nesPaletteRam,32)..string.rep('\0',12)
end,emu.callbackType.exec,0x8000,0xffff)
emu.addEventCallback(function() emu.setInput({start=field>=0 and field<2},0) end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 if field<0 then pending=true;return end
 if field==59 then log:write(snap or '') end
 if field>=59 then
  local png=emu.takeScreenshot()
  log:write(string.pack('<I4I4',field,#png),png)
 end
 if field==63 then log:close();emu.stop(0);return end
 field=field+1
end,emu.eventType.endFrame)
'''
    f=OUT/'tests/nes-functional/catfield.lua'
    f.parent.mkdir(parents=True,exist_ok=True)
    f.write_text(lua)
    with patch.object(ref,'ROOT',OUT):
        data=ref.run_script('catpc',GAME,'catfield',OUT,SLOT=json.dumps(state().hex()))
    offset=data.index(b'\n')+1+2048+2048+256+32+12
    for i in range(5):
        assert int.from_bytes(data[offset:offset+4],'little')==59+i
        size=int.from_bytes(data[offset+4:offset+8],'little')
        png=data[offset+8:offset+8+size]
        assert png.startswith(b'\x89PNG')
        if not i:
            (OUT/'catfield.trace').write_bytes(data[:offset]+png)
        key='catfield' if i==0 else f'catrun{i}'
        (OUT/(key+'.png')).write_bytes(png)
        offset+=8+size
    assert offset==len(data)
    assert len(seed('catfield',OUT=OUT))==21264


if __name__=='__main__':
    if '--rtl' in sys.argv:
        checkpoint=seed('catfield',OUT=OUT)
        exact='--nmi' in sys.argv
        if exact:
            # The reference checkpoint callback has already accepted NMI.
            # T65's SS_2 bit 35 remembers the active-low interrupt pin.
            # Leaving this bit high intentionally injects a second edge.
            assert checkpoint[40]&16 and checkpoint[41]&32
            checkpoint[20]&=~8
        cat(checkpoint=checkpoint,follow='--follow' in sys.argv,exact=exact)
    else:reference()
