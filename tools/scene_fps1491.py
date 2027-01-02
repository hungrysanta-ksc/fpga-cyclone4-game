# SPDX-License-Identifier: MIT
"""BUILDING slot 1. Export attack NMI states for MN4 replay."""
from pathlib import Path
import json,struct
from unittest.mock import patch
from nes_library1458 import save,rom
import probe_surom1085 as ref
OUT=ref.ROOT.parent/'probes/nes-window1491'
CRC=0xdbb3bc30

def capture():
    lua=(ref.ROOT/'tests/nes-functional/star1108.lua').read_text().split('local initialized=false')[0]
    lua=lua.replace('65535)-1','65535)-2').replace('m.nesSaveRam,13072,1024','m.nesWorkRam,13072,8192')
    lua=lua.replace('0x2001,0,','0x2001,bits(5,5,255),')
    src=(ref.ROOT/'tests/nes-functional/play1102.lua').read_text()
    src=src[:src.index('emu.addEventCallback(function()')]+src[src.index('local function dump'):src.index(' local png=')]
    src=src.replace('local function dump',"""local src=(@SLOT@):gsub("..",function(pair)return string.char(tonumber(pair,16))end)
"""+lua+"""
local pending=false
frame=-1
emu.addMemoryCallback(function(a)
 if pending then pending=false;init();sel=bits(33,10,3)*64+bits(33,7,7);mir=1-bits(33,12,1)
 ram=bits(33,31,1)*128+bits(33,35,1)*64;latch=bits(33,15,255);irq=bits(33,13,1)
 regs={2*bits(33,39,255),2*bits(33,47,255),bits(33,55,255),bits(34,0,255),bits(34,8,255),bits(34,16,255),bits(34,24,63),bits(34,30,63)}
 frame=0;return bits(1,16,255) end
end,emu.callbackType.exec,0x8000,0xffff)
local function dump""")
    src+=r"""
 local png=frame%60==0 and emu.takeScreenshot() or ''
 out:write(string.pack('<I4',#png),png)
end
local nmi=emu.read(0xfffa,m.nesMemory)+256*emu.read(0xfffb,m.nesMemory)
emu.addEventCallback(function()
 local t=frame%120
 if frame>=2 then emu.setInput({left=t<55,right=t>=60 and t<115,b=frame%10<4},0) end
end,emu.eventType.inputPolled)
emu.addMemoryCallback(snap,emu.callbackType.exec,nmi,nmi)
emu.addEventCallback(function()
 if frame<0 then pending=true;return end
 frame=frame+1
 if frame>=3200 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    f=OUT/'tests/nes-functional/transition.lua'
    f.parent.mkdir(parents=True,exist_ok=True)
    f.write_text(src)
    with patch.object(ref,'ROOT',OUT):
        data=ref.run_script('pc',rom(CRC),'transition',OUT,SLOT=json.dumps(save(CRC,1,6).read_bytes()[36:].hex()),
                           FRAME=2540,HKROM='false',SU='false',BLANK_NMI='true')
    i=0
    rows=[]
    while i<len(data):
        start=i
        j=data.index(b'\n',i)
        meta=data[i:j].decode()
        frame=int(meta.split()[0])
        rows.append(meta)
        i=j+1+4384
        for k in range(3):i+=4+struct.unpack_from('<I',data,i)[0]
        (OUT/f's{frame}.trace').write_bytes(data[start:i])
        size=struct.unpack_from('<I',data,i)[0]
        i+=4
        if size:(OUT/f's{frame}.png').write_bytes(data[i:i+size])
        i+=size
    (OUT/'pc.txt').write_text('\n'.join(rows))
    print(len(rows))
if __name__=='__main__':capture()
