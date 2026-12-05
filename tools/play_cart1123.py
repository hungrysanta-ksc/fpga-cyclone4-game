"""Trace mapper writes, the addressed conflict byte and the next rendered frame."""
from prepare_cart1123 import *
from play_cart1102 import capture
import probe_surom1085 as r
import sys

FRAMES={'air':1850,'contra':1350}
def reference(key,frame):
    s=(ROOT/'tests/nes-functional/play1102.lua').read_text()
    s=s.replace('local m=emu.memType','local m=emu.memType\nlocal history={}')
    s=s.replace(' bank=v',' history[#history+1]=string.pack("<I2I2BB",frame,a,v,emu.read(a,m.nesMemory))\n bank=v & emu.read(a,m.nesMemory)')
    s=s.replace('out:close();emu.stop(0)','out:write("BANKTRACE",table.concat(history));out:close();emu.stop(0)')
    s=s.replace('frame<740','frame<330' if key=='air' else 'frame<300')
    if key=='air':
        s=s.replace(' local dq=@SU@',''' if frame>=330 then
    emu.setInput({b=frame%33<5,a=frame%47<5,down=frame<670 and frame%49<4,start=frame>=600 and frame<850 and frame%107<5,right=frame>=1000 and frame%150<35},0)
    return
 end
 local dq=@SU@''')
    previous=r.ROOT
    try:
        for path,n in ((OUT,frame),(OUT/'following',frame+1)):
            script=path/'tests/nes-functional/play1102.lua'
            script.parent.mkdir(parents=True,exist_ok=True)
            script.write_text(s if n==frame else s.replace('emu.addEventCallback(function()', 'emu.addEventCallback(function()\n'+f' if frame>={frame} then emu.setInput({{up=true}},0);return end',1))
            r.ROOT=path
            capture(key,n,OUT=path,rom=rom)
    finally:r.ROOT=previous

if __name__=='__main__':
    for k in sys.argv[1:] or GAMES:reference(k,FRAMES[k])
