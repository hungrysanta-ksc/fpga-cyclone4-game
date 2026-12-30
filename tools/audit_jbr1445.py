# SPDX-License-Identifier: MIT
from prepare_boards1311 import PROBES
from pathlib import Path
import probe_surom1085 as ref
root=PROBES/'nes-window1445/jbr'
ref.ROOT=root
d=root/'tests/nes-functional'
d.mkdir(exist_ok=True,parents=True)
(d/'audit.lua').write_text("""local out=io.open(@OUT@,'wb')
local frame=0
local flags={}
emu.addMemoryCallback(function(a,v)
 if a==0x5011 then v=0 end
 if a==0x5000 or a==0x5004 then v=v&48 end
 if a==0x5003 or a==0x5007 then v=v>>3 end
 if (a>=0x5000 and a<0x5100) and a~=0x5000 and a~=0x5004 and a~=0x5010 and a~=0x5011 and a~=0x5015 and a~=0x5003 and a~=0x5007 then return end
 local s=string.format('%04x %02x',a,v)
 if flags[s]==nil then flags[s]=1;out:write(s..'\\n') end
end,emu.callbackType.write,0x5000,0x5204)
emu.addEventCallback(function()
 emu.setInput({start=frame>180 and frame<1300 and frame%105<5,a=frame>350 and frame%31<5},0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if frame==5400 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
""")
if __name__=='__main__':
    trace=ref.run_script('audit',Path.home()/'Downloads/nes9/Just Breed (J).nes','audit',root,disable_db=True)
    observed={}
    for line in trace.decode().splitlines():
        addr,value=(int(s,16) for s in line.split())
        # Only bit 7 (IRQ) and bit 0 (PCM read) affect 5010. Bit 6 is also written.
        observed.setdefault(addr,set()).add(value & 0x81 if addr==0x5010 else value)
    for addr,values in {0x5000:{48},0x5004:{48},0x5010:{0},0x5100:{3},0x5101:{3},0x5105:{68},0x5130:{0}}.items():
        assert observed[addr]==values,(hex(addr),observed[addr])
    assert 0x5011 not in observed
    assert not set(range(0x5128,0x512c)) & observed.keys()
    print("PASS JBR fixed geometry and held, constant-volume pulse controls for 5400 frames")
