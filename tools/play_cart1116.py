"""Trace mapper writes, the addressed conflict byte and the next rendered frame."""
from prepare_cart1116 import *
from play_cart1102 import capture
import probe_surom1085 as r
import sys

FRAMES={'argos':1800,'arma':1950}
def reference(key,frame):
    s=(ROOT/'tests/nes-functional/play1102.lua').read_text()
    s=s.replace('local m=emu.memType','local m=emu.memType\nlocal history={}')
    s=s.replace(' bank=v',' history[#history+1]=string.pack("<I2I2BB",frame,a,v,emu.read(a,m.nesMemory))\n bank=v'+(' & emu.read(a,m.nesMemory)' if key=='argos' else ''))
    s=s.replace('out:close();emu.stop(0)','out:write("BANKTRACE",table.concat(history));out:close();emu.stop(0)')
    if key=='arma':
        s=s.replace(' local dq=@SU@',''' if frame>=900 then
    emu.setInput({right=frame<1190 or frame>=1490 and frame<1710, a=frame>1190 and frame%37<5,
                  b=frame>1100 and frame%61<4,up=frame>=1230 and frame<1480,start=false},0)
    return
 end
 local dq=@SU@''')
    previous=r.ROOT
    try:
        for path,n in ((OUT,frame),(OUT/'following',frame+1)):
            script=path/'tests/nes-functional/play1102.lua'
            script.parent.mkdir(parents=True,exist_ok=True)
            script.write_text(s if n==frame else s.replace(' local dq=@SU@',f' if frame>={frame} then emu.setInput({{up=true}},0);return end\n local dq=@SU@').replace('if frame>=900 then',f'if frame>=900 and frame<{frame} then'))
            r.ROOT=path
            capture(key,n,OUT=path,rom=rom)
    finally:r.ROOT=previous

if __name__=='__main__':
    for k in sys.argv[1:] or GAMES:reference(k,FRAMES[k])
