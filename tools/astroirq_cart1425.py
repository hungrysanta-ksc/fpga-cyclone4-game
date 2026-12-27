# SPDX-License-Identifier: MIT
"""Identify active MMC3 CHR writes and trace the first fetches after them."""
from collections import Counter
from unittest.mock import patch
import json
import probe_surom1085 as ref
from astro_cart1425 import ROOT, rom

LUA = """local out=assert(io.open(@OUT@,"wb"))
local f,sel,n,pending=0,0,0,0
emu.addMemoryCallback(function(a,v)
 local reg=a&0xe001
 if reg==0x8000 then sel=v;return end
 if reg~=0x8001 or (sel&7)>5 then return end
 local s=emu.getState()
 if s['ppu.scanline']>=240 or s['ppu.scanline']<0 then return end
 n=n+1
 out:write(table.concat({'w',f,s['ppu.scanline'],s['ppu.cycle'],sel,v,a},' '),'\\n')
 pending=4
end,emu.callbackType.write,0x8000,0x9fff)
emu.addMemoryCallback(function(a,v)
 if pending==0 then return end
 local s=emu.getState()
 local p=emu.convertAddress(a,emu.memType.nesPpuMemory,emu.cpuType.nes)
 out:write(table.concat({'r',f,s['ppu.scanline'],s['ppu.cycle'],a,v,p.address},' '),'\\n')
 pending=pending-1
end,emu.callbackType.read,0,0x1fff,emu.cpuType.nes,emu.memType.nesPpuMemory)
emu.addEventCallback(function() emu.setInput({},0) end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 f=f+1
 if f==1400 or n>=96 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""

def capture(key):
    root = ROOT/'irq'
    script = root/'tests/nes-functional/events.lua'
    script.parent.mkdir(exist_ok=True,parents=True)
    script.write_text(LUA)
    with patch.object(ref,'ROOT',root):
        data=ref.run_script(key,rom(key),'events',root,disable_db=True)
    (root/(key+'-irq.txt')).write_bytes(data)
    raw=rom(key).read_bytes()
    assert len(raw)==0xc0010
    writes=[]; matches=[]; reads=[]
    for rec in data.decode().splitlines():
        typ,*fields=rec.split()
        f,y,x,a,v,p=map(int,fields)
        if typ=='w':
            writes.append((f,y,x,a,v,p))
            reads.append(0)
            continue
        assert typ=='r'
        reads[-1]+=1
        assert raw[0x80010+p]==v
        ff,yy,xx,sel,bank,reg=writes[-1]
        assert f==ff
        index=(a>>10)^(4 if sel&128 else 0)
        register=index-2 if index>=4 else index>>1
        if register==(sel&7):
            matches.append([f,y,x,reg,register,bank,p,(y-yy)*341+x-xx])
    assert len(writes)>=96 and min(reads)==max(reads)==4
    result=dict(writes=len(writes),reads=sum(reads),first=writes[0][0],
                matched=len(matches),gaps=dict(sorted(Counter(row[-1] for row in matches).items())))
    print(key,result,flush=True)
    return result

if __name__=='__main__':
    result={key:capture(key) for key in ('astro','dx')}
    (ROOT/'irq/result.json').write_text(json.dumps(result,indent=2))
