"""Log mid-screen PPU and mapper writes in the same gameplay capture."""
from play_cart1140 import *

def split(key,frame):
    script(OUT,key,False,frame)
    file=OUT/'tests/nes-functional/play1102.lua'
    lua=file.read_text()
    lua=lua.replace('local m=emu.memType','''local m=emu.memType
local function watch(a,v)
 if frame==@FRAME@ then
  local s=emu.getState()
  if s['ppu.scanline']<240 then
   out:write(string.format('%d %d %04x %02x\\n',s['ppu.scanline'],s['ppu.cycle'],a,v))
  end
 end
end
emu.addMemoryCallback(watch,emu.callbackType.write,0x8000,0xffff)
emu.addMemoryCallback(watch,emu.callbackType.write,0x2000,0x2007)''')
    lua=lua.replace('out:write(png,table.concat(shots));out:close();emu.stop(0)',""" if frame==@FRAME@ then
  out:write(png,'END_FIRST_NMI')
 else
  out:write('NEXT_NMI',png);out:close();emu.stop(0)
 end""").replace(' local s=emu.getState()\n if s', ' if frame>@FRAME@ then out:write("END_WRITES") end\n local s=emu.getState()\n if s')
    file.write_text(lua)
    result=ref.run_script(key+'-split',rom(key),'play1102',OUT,FRAME=frame,HKROM='false',SU='false',BLANK_NMI='false')
    head,rest=result.split(b'END_FIRST_NMI')
    assert head==(OUT/(key+'.trace')).read_bytes()
    body,png=rest.split(b'NEXT_NMI')
    assert png==(OUT/'following'/(key+'.png')).read_bytes()
    (OUT/(key+'-writes.txt')).write_bytes(body.split(b'END_WRITES')[0])

def series():
    from PIL import Image
    import json
    script(OUT,'don2',False,1050)
    file=OUT/'tests/nes-functional/play1102.lua'
    lua=file.read_text()
    lua=lua[:lua.index('local function dump')]+"""local dot=-1
emu.addMemoryCallback(function(a,v)
 if frame>=1000 and v==64 then
  local s=emu.getState()
  if s['ppu.scanline']==62 then dot=s['ppu.cycle'] end
 end
end,emu.callbackType.write,0x8002,0x8002)
emu.addMemoryCallback(function()
 if frame>=1001 then
  local p=emu.getScreenBuffer()
  out:write(string.pack('<I2i2',frame-1,dot))
  for i=201,207 do out:write(string.pack('>I3',p[62*256+1+i])) end
  if frame==1051 then
   for i=1,256*240 do out:write(string.pack('>I3',p[i])) end
  end
 end
 dot=-1
 if frame>=1121 then out:close();emu.stop(0) end
end,emu.callbackType.exec,0xc003,0xc003)
emu.addEventCallback(function()
 frame=frame+1
 if frame>1200 then emu.stop(1) end
end,emu.eventType.endFrame)
"""
    file.write_text(lua)
    raw=ref.run_script('don2-scan',rom('don2'),'play1102',OUT)
    import struct
    rows=[]
    while raw:
        frame,dot=struct.unpack_from('<Hh',raw)
        cols=[tuple(raw[i:i+3]) for i in range(4,25,3)]
        raw=raw[25:]
        if frame==1050:
            buf,raw=raw[:256*240*3],raw[256*240*3:]
            Image.frombytes('RGB',(256,240),buf).save(OUT/'don2-buffer.png')
        rows.append([frame,dot,cols.count((92,228,48)),cols.count((0,0,0))])
    (OUT/'don2-dot.json').write_text(json.dumps(rows))

if __name__=='__main__':
    split('don2',1050)
    series()
