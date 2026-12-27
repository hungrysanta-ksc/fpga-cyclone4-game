# SPDX-License-Identifier: MIT
"""Local controller-free reference. Store address timing only, no ROM or pixels."""
from pathlib import Path
import struct
from collections import Counter
from unittest.mock import patch
from zlib import crc32
from prepare_fps1414 import OUT
import probe_surom1085 as ref

CODE="""
local out=assert(io.open(@OUT@,"wb"))
local mask=0
local function log(addr)
 local s=emu.getState()
 out:write(string.pack("<I4i2I2I2B",s.frameCount,s['ppu.scanline'],s['ppu.cycle'],addr,mask))
end
emu.addEventCallback(function() emu.setInput({},0) end,emu.eventType.inputPolled)
emu.addMemoryCallback(function(a,v)
 if (a&7)==1 and mask~=v then mask=v;log(8192) end
end,emu.callbackType.write,0x2000,0x3fff)
emu.addMemoryCallback(function(a,v) log(a) end,emu.callbackType.write,0x0000,0x1fff,emu.cpuType.nes,emu.memType.nesPpuMemory)
emu.addEventCallback(function()
 if emu.getState().frameCount>=3700 then log(8193);out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""

def capture():
    path=Path.home()/'Downloads/frame/Contra (U) [!].nes'
    assert crc32(path.read_bytes())==0xc50a8304
    root=OUT/'reference'
    file=root/'tests/nes-functional/chr.lua'
    file.parent.mkdir(exist_ok=True,parents=True)
    file.write_text(CODE)
    with patch.object(ref,'ROOT',root):
        return ref.run_script('demo',path,'chr',root,disable_db=True)

def events(data):
    rows=list(struct.iter_unpack('<IhHHB',data))
    assert rows[-1][3]==8193 and rows[-1][0]>=3700
    return rows

def summary(data):
    rows=events(data)
    writes=Counter(f for f,y,x,a,m in rows if a<8192)
    # Locate contiguous periods with both planes off across frame boundaries.
    spans=[]
    masks=[r for r in rows if r[3]==8192]
    for (f,_,_,_,m),(last,*_) in zip(masks,masks[1:]):
        if m&24 or last-f<8:continue
        active=[k for k in writes if f<=k<last]
        if active:
            spans.append(dict(disable_frame=f,enable_frame=last,first=min(active),last=max(active),
                              chr_bytes=sum(writes[k] for k in active)))
    return dict(source="Mesen, database disabled, no input",frames=rows[-1][0],
                frames_writing=len(writes),chr_bytes=sum(writes.values()),
                frames_900_1499_bytes=sum(writes[f] for f in range(900,1500)),
                blank_intervals_with_writes=spans)

if __name__=='__main__':
    print(summary(capture()))
