# SPDX-License-Identifier: MIT
"""Close slot-1 inventory, finish battle and walk to the next encounter."""
from trace_fps1443 import OUT,ref,scenario
from struct import unpack_from

def walk():
    ref.ROOT=OUT
    file,body,init=scenario(True)
    key='next121'
    src="""local out=assert(io.open(@OUT@,'wb'))
local frame=0
"""+init+r"""
local lo,hi,n=8192,-1,0
emu.addMemoryCallback(function(a,v)
 if not restored then return end
 local p=emu.convertAddress(a,m.nesPpuMemory,emu.cpuType.nes)
 if p.memType~=m.nesChrRam then return end
 local k=p.address
 lo=math.min(lo,k);hi=math.max(hi,k);n=n+1
end,emu.callbackType.write,0,8191,emu.cpuType.nes,m.nesPpuMemory)
emu.addEventCallback(function()
 local pad={b=frame==10 or frame==11,a=frame>30 and frame%12<5}
 if frame>=1800 then
   pad.right=frame%240<120
   pad.left=not pad.right
 end
 emu.setInput(pad,0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 if not restored then return end
 frame=frame+1
 if n>0 then out:write(string.format("%d %d %d %d\n",frame,lo,hi,n)) end
 lo=8192;hi=-1;n=0
 if frame%300==0 then
  local pic=emu.takeScreenshot()
  out:write("PNG ",string.pack("<I4",#pic),pic)
 end
 if frame>=4200 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    (OUT/'tests/nes-functional/next121.lua').write_text(src)
    data=ref.run_script(key,file,key,OUT,disable_db=True,HEX=body.hex())
    for no in range(300,4201,300):
        left,right=data.split(b'PNG ',1)
        n=unpack_from('<I',right)[0]
        (OUT/f'{key}-{no}.png').write_bytes(right[4:n+4])
        data=left+right[n+4:]
    (OUT/(key+'.txt')).write_bytes(data)
    print(len(data.splitlines()))

if __name__=='__main__':walk()
