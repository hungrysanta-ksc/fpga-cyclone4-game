# SPDX-License-Identifier: MIT
"""Recover a VRC4d NMI reference from the supplied in-transition slot."""
from test_boards1350 import OUT,slot,rom
from prepare_boards1311 import REPO
import probe_surom1085 as ref
import sys


def capture(root,button,end):
    scripts=root/'tests/nes-functional'
    scripts.mkdir(exist_ok=True,parents=True)
    source=REPO/'tests/nes-functional'
    lua=(source/'play1102.lua').read_text()
    init=(source/'star1108.lua').read_text()
    init=init[:init.index(' local banks=')]+"""
 local function put(a,v) emu.write(a,v,m.nesMemory) end
 put(0x8000,bits(33,0,31));put(0xa000,bits(33,5,31))
 put(0x9004,bits(33,10,1)*2);mir=bits(33,11,3);put(0x9000,mir)
 for i=0,7 do
  local a=0xb000+(i//2)*4096+(i%2)*4
  put(a,bits(34,8*i,15));put(a+8,bits(34,8*i+4,15))
 end
 put(0xf000,bits(33,13,15));put(0xf008,bits(33,17,15))
 put(0xf004,bits(33,39,1)+bits(33,38,1)*2+bits(33,40,1)*4)
 """+init[init.index(' emu.write(0x2000'):]
    init=init[:init.index(' emu.write(0xc000')]+init[init.index(' local s=emu.getState()'):]
    init=init[:init.index(' s["mapper.irqCounter"]')]+init[init.index(' s["ppu.videoRamAddr"]'):]
    init=init.replace('nesSaveRam,13072,1024','nesSaveRam,13072,math.min(8192,emu.getMemorySize(m.nesSaveRam))')
    init=init.replace('65535)-1','65535)-2').replace('emu.write(0x2001,0,','emu.write(0x2001,bits(5,5,255),')
    init=init[:init.index('   initialized=true;init()')]+"""
   initialized=true
   local ok,msg=pcall(init)
   if not ok then out:write(tostring(msg));out:close();emu.stop(0) end
 end
end,emu.callbackType.exec,0xf8f9,0xf8f9)
"""
    init=init.replace('2300','200')
    lua=lua[:lua.index(' bank=v')]+"""
 if a>>12==9 and (a&5)==0 then mir=v&3 end
end,emu.callbackType.write,0x8000,0xffff)
emu.addEventCallback(function() emu.setInput({right=frame>=210 and """+button+"""},0) end,emu.eventType.inputPolled)
local src=\""""+''.join('\\%03d'%b for b in slot())+'"\n'+init+'\n'+lua[lua.index('local function dump'):]
    lua=lua.replace('if frame<@FRAME@','if not initialized or frame<@FRAME@').replace('frame%150==0','false')
    lua=lua.replace(' out:write(table.concat({frame',r"""
 out:write('FRAME ',frame,'\n')
 for k,v in pairs(s) do
  if k:find('^mapper%.') then out:write(k,'=',tostring(v),'\n') end
 end
 out:write('TRACE\n')
 for i=0,7 do regs[i+1]=(s['mapper.loCHRRegs'..i]|(s['mapper.hiCHRRegs'..i]<<4))&255 end
 out:write(table.concat({frame""")
    lua=lua.replace('out:write(png,table.concat(shots));out:close();emu.stop(0)',"out:write(png,'END_NMI')").replace('if frame>@FRAME@+400 then out:close();emu.stop(1)',f"if frame>{end} then out:close();emu.stop(0)")
    lua=lua.replace('local initialized=false',"""local initialized=false
local writes={}
local function ppuwrite(a,v)
 if not initialized or frame<202 then return end
 local s=emu.getState()
 local y,x=s['ppu.scanline'],s['ppu.cycle']
 if y>=0 and y<240 then
  writes[#writes+1]=string.format('%d %d %d %04x %02x',frame,y,x,a,v)
 end
end
emu.addMemoryCallback(ppuwrite,emu.callbackType.write,0x2000,0x2007)
emu.addMemoryCallback(ppuwrite,emu.callbackType.write,0x8000,0xffff)
""").replace("then out:close();emu.stop(0) end",r"then out:write(table.concat(writes,'\n'));out:close();emu.stop(0) end")
    (scripts/'resume.lua').write_text(lua)
    ref.ROOT=root
    raw=ref.run_script('resume',rom('tmnt'),'resume',root,disable_db=True,FRAME=202,SU='false',BLANK_NMI='true')
    assert raw.startswith(b'FRAME '),raw[:128]
    (root/'writes.txt').write_bytes(raw.rsplit(b'END_NMI',1)[-1])
    frames={}
    with (root/'tmnt.states').open('wb') as states:
        for part in raw.split(b'END_NMI')[:-1]:
            regs,data=part.split(b'TRACE\n')
            n=int(data.split(b' ',1)[0])
            assert n not in frames
            frames[n]=data
            states.write(regs)
            (root/f'tmnt{n}.trace').write_bytes(data)
            (root/f'tmnt{n}.png').write_bytes(data[data.index(b'\x89PNG'):])
    print(len(frames),min(frames),max(frames))


if __name__=='__main__':
    capture(OUT/sys.argv[1],sys.argv[2],int(sys.argv[3]))
