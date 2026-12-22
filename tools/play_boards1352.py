# SPDX-License-Identifier: MIT
from test_boards1352 import OUT,rom
from play_cart1160 import base,pulses
import sys
from test_boards1352 import slot,PROBES
import probe_surom1085 as ref
from prepare_boards1311 import REPO
from pathlib import Path
import tempfile

def reference(key):
    z=key.startswith('slot')
    root=OUT/key
    scripts=root/'tests/nes-functional'
    scripts.mkdir(exist_ok=True,parents=True)
    lua="""local out=assert(io.open(@OUT@,'wb'))
local m=emu.memType
local frame=0
local initialized=false
"""
    if z:
        src=slot(int(key[-1]))
        init=(REPO/'tests/nes-functional/star1108.lua').read_text()
        init=init[:init.index(' local banks=')].replace('11024','268040').replace('13072,1024','268040,16384').replace('8976,2048','263944,2048').replace('nesInternalRam,268040,2048','nesInternalRam,265992,2048')+"""
 local function put(a,v) emu.write(a,v,m.nesMemory) end
 put(0x5100,1);put(0x5101,3);put(0x5104,2)
 for i=0,1023 do put(0x5c00+i,src:byte(777+i)) end
 for i=0,262143 do emu.write(i,src:byte(1801+i),m.nesChrRam) end
 put(0x5102,bits(33,32,1)*2);put(0x5103,bits(33,33,1))
 local nt=0
 for i=0,3 do nt=nt|(bits(33,28+i,1)<<(2*i)) end
 put(0x5105,nt);put(0x5113,bits(33,44,1))
 put(0x5115,128+bits(33,7,127));put(0x5117,128+bits(33,21,127))
 for i=0,7 do put(0x5120+i,bits(34,8*i,255)) end
 put(0x5203,bits(33,34,255));put(0x5204,128*bits(33,42,1))
 """+init[init.index(' emu.write(0x2000'):]
        init=init[:init.index(' emu.write(0xc000')]+init[init.index(' local s=emu.getState()'):]
        init=init[:init.index(' s["mapper.irqCounter"]')]+init[init.index(' s["ppu.videoRamAddr"]'):]
        init=init[:init.index('local initialized=false')].replace('65535)-1','65535)-2').replace('emu.write(0x2001,0,','emu.write(0x2001,bits(5,5,255),')
        lua+='local src="'+''.join('\\%03d'%b for b in src)+'"\n'+init+r"""
emu.addMemoryCallback(function()
 if not initialized and frame>=400 then
   local ok,msg=pcall(init)
   if not ok then out:write(tostring(msg));out:close();emu.stop(0) end
   initialized=true
   frame=0
 end
end,emu.callbackType.exec,0xcb3b,0xcb3b)
"""
    else:lua+='initialized=true\n'
    lua+=r"""
local function log(a,v)
 if not initialized or (frame>80 and frame<700) or frame>1080 then return end
 if a>=0x2000 and a<=0x3fff and (a&7)==7 then return end
 local s=emu.getState()
 out:write(string.format('%d %d %d %04x %02x\n',frame,s['ppu.scanline'],s['ppu.cycle'],a,v))
end
emu.addMemoryCallback(log,emu.callbackType.write,0x5100,0x5206)
emu.addMemoryCallback(log,emu.callbackType.write,0x2000,0x2007)
emu.addEventCallback(function()
 if initialized and (frame<6 or frame%30==0) then
  local file=assert(io.open('@DIR@/'..frame..'.png','wb'))
  file:write(emu.takeScreenshot());file:close()
 end
 frame=frame+1
 if (initialized and frame>@END@) or frame>1500 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'game.nes'
        path.write_bytes(rom('z2' if z else 'gaiden').read_bytes())
        (scripts/'trace.lua').write_text(lua.replace('@DIR@',Path(tmp).as_posix()).replace('@END@','480' if z else '1100'))
        ref.ROOT=root
        trace=ref.run_script(key,path,'trace',root,disable_db=True)
        for file in Path(tmp).glob('*.png'):(root/file.name).write_bytes(file.read_bytes())
        print(key,len(trace),trace[:64],flush=True)


if __name__=='__main__' and sys.argv[1]=='reference':
    for key in sys.argv[2:]:reference(key)
elif __name__=='__main__':
    base.OUT=OUT/sys.argv[1]
    base.OUT.mkdir(exist_ok=True,parents=True)
    base.rom=rom
    base.pulses=(lambda _: {}) if sys.argv[1]=='idle' else pulses
    base.capture('gaiden',nmi_offset=1048576,interval=60,limit=3602)
