"""Trace mapper writes, the addressed conflict byte and the next rendered frame."""
from prepare_cart1122 import *
from play_cart1102 import capture
import probe_surom1085 as r
import sys

FRAMES={'genjin':1620,'momo':4200}
def reference(key,frame):
    s=(ROOT/'tests/nes-functional/play1102.lua').read_text()
    s=s.replace('local m=emu.memType','local m=emu.memType\nlocal history={}')
    s=s.replace(' bank=v',' history[#history+1]=string.pack("<I2I2BB",frame,a,v,emu.read(a,m.nesMemory))\n bank=v')
    s=s.replace('out:close();emu.stop(0)','out:write("BANKTRACE",table.concat(history));out:close();emu.stop(0)')
    if key=='genjin':s=s.replace('frame<740','frame<470')
    if key=='momo':
        s=s.replace('frame<740','frame<3700').replace('frame>760 and','frame>4000 and')
    previous=r.ROOT
    try:
        for path,n in ((OUT,frame),(OUT/'following',frame+1)):
            script=path/'tests/nes-functional/play1102.lua'
            script.parent.mkdir(parents=True,exist_ok=True)
            script.write_text(s if n==frame else s.replace(' local dq=@SU@',f' if frame>={frame} then emu.setInput({{up=true}},0);return end\n local dq=@SU@'))
            r.ROOT=path
            capture(key,n,OUT=path,rom=rom,disable_db=(key=='momo'))
    finally:r.ROOT=previous

if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    for k in sys.argv[1:] or FRAMES:reference(k,FRAMES[k])
