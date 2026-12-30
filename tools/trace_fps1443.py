# SPDX-License-Identifier: MIT
"""Local reference replay. Save only counters and local screenshots outside git."""
from pathlib import Path
from zlib import crc32
from struct import unpack_from
import re, json, collections
import probe_surom1085 as ref
from prepare_fps1442 import OUT as PRIOR
OUT=PRIOR.parent/'nes-window1443'
DL=Path.home()/'Downloads'

def scenario(item):
    if item:
        file=next((DL/'test').glob('Final Fantasy III*DWYN*.nes'))
        save=next(DL.glob('4be84aa7-80000-1a*.nsv')).read_bytes()
        header=unpack_from('<4s8I',save)
        assert header[:7]==(b'NESS',1,crc32(file.read_bytes()),524288,1,21264,109)
        assert crc32(save[:32])==header[8]
        init=Path('tools/survey_slot_cart1426.lua').read_text().replace('{m.nesInternalRam','{m.nesChrRam,784,8192},{m.nesInternalRam')
        init=init.replace('preroll==30','preroll==25').replace('assert(elapsed<=24)','assert(elapsed<=1200,elapsed)')
        assert save[44:47]==bytes.fromhex('84fba5')
    else:
        import boss_fps1442
        file=boss_fps1442.ff
        save=next(DL.glob('7e762cf6*1b*.nsv')).read_bytes()
        lua=PRIOR/'tests/nes-functional/battle.lua'
        if not lua.exists():boss_fps1442.capture()
        text=lua.read_text()
        init=text[text.index('local m=emu.memType\nlocal data='):text.index('local function dump')]
    assert crc32(save[36:])==unpack_from('<I',save,28)[0]
    return file,save[36:],init

def trace(item):
    key='item' if item else 'boss'
    file,body,init=scenario(item)
    ref.ROOT=OUT
    scripts=OUT/'tests/nes-functional'
    scripts.mkdir(exist_ok=True,parents=True)
    src="""local out=assert(io.open(@OUT@,'wb'))
local frame=0
"""+init+"""
local t,prev={},{}
local count,changed,nt,delta,last,first=0,0,0,0,0,999999
local function watch(a,v)
 if not restored then return end
 if a>=8192 then nt=nt+1;return end
 local p=emu.convertAddress(a,m.nesPpuMemory,emu.cpuType.nes)
 if p.memType~=m.nesChrRam then return end
 local k=p.address
 count=count+1
 if prev[k]~=v then changed=changed+1 end
 prev[k]=v
 t[k>>4]=true
 local s=emu.getState()
 last=s['ppu.scanline']*341+s['ppu.cycle']
 if first>last then first=last end
end
emu.addMemoryCallback(watch,emu.callbackType.write,0,0x2fff,emu.cpuType.nes,m.nesPpuMemory)
emu.addEventCallback(function() emu.setInput({a=@A@},0) end,emu.eventType.inputPolled)
local image={}
emu.addEventCallback(function()
 if not restored then return end
 frame=frame+1
 if frame==1 then for i=0,8191 do prev[i]=emu.read(i,m.nesChrRam) end end
 local pix=emu.getScreenBuffer()
 local diff=0
 for i=2049,59392 do if pix[i]~=image[i] then diff=diff+1 end end
 image=pix
 local tags={}
 for k in pairs(t)do tags[#tags+1]=k end
 table.sort(tags)
 out:write(table.concat({frame,diff,count,changed,nt,first,last,table.concat(tags,',')},' '),'\n')
 count=0;changed=0;nt=0;t={};first=999999;last=0
 if frame==@SHOT@ or frame==@LIMIT@ then
  local pic=emu.takeScreenshot()
  out:write('PNG ',string.pack('<I4',#pic),pic)
 end
 if frame==@LIMIT@ then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    (scripts/(key+'.lua')).write_text(src.replace(",'\n')",",'\\n')"))
    data=ref.run_script(key,file,key,OUT,disable_db=True,HEX=body.hex(),A='false' if item else 'frame>5 and frame%20<5',SHOT=65 if item else 220,LIMIT=360 if item else 330)
    assert not data.startswith(b'FAIL'),data[:128]
    for no in (1,2):
        left,right=data.split(b'PNG ',1)
        n=unpack_from('<I',right)[0]
        (OUT/f'{key}{no}.png').write_bytes(right[4:n+4])
        data=left+right[n+4:]
    (OUT/(key+'.txt')).write_bytes(data)
    print(key,len(data.splitlines()))
if __name__=='__main__':
    for item in (True,False):trace(item)
