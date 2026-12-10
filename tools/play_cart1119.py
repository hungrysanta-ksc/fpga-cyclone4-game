"""Capture the game NMI, CPU register writes and the next rendered frame."""
from prepare_cart1119 import *
from play_cart1102 import capture
import probe_surom1085 as r
import sys
FRAMES={'deja':2200}

def reference(key,frame,path=OUT):
    s=(ROOT/'tests/nes-functional/play1102.lua').read_text()
    s=s.replace('local m=emu.memType','''local m=emu.memType
local history={}
emu.addMemoryCallback(function(a,v)
 history[#history+1]=string.pack("<I2I2B",frame,a,v)
end,emu.callbackType.write,0x4020,0x7fff)''')
    s=s.replace(' bank=v',' history[#history+1]=string.pack("<I2I2B",frame,a,v)\n bank=v')
    s=s.replace('out:close();emu.stop(0)','''out:write("BANKTRACE",table.concat(history),"IRQSTATE")
 for k,v in pairs(s) do
  if k:lower():find("irq") or k:lower():find("mapper") then out:write(k,"=",tostring(v),"\\n") end
 end
 out:close();emu.stop(0)''')
    previous=r.ROOT
    try:
        for dest,n in ((path,frame),(path/'following',frame+1)):
            script=dest/'tests/nes-functional/play1102.lua'
            script.parent.mkdir(parents=True,exist_ok=True)
            script.write_text(s if n==frame else s.replace(' local dq=@SU@',f' if frame>={frame} then emu.setInput({{up=true}},0);return end\n local dq=@SU@'))
            r.ROOT=dest
            capture(key,n,OUT=dest,rom=rom)
    finally:r.ROOT=previous
if __name__=='__main__':reference('deja',FRAMES['deja'])
