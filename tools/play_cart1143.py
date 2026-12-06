from prepare_cart1142 import OUT as PRIOR,rom,copytree,CARTS,GAMES,ROOT
from play_cart1142 import ref,script
from pathlib import Path
import tempfile
OUT=PRIOR.with_name('nes-cart1143')
frames=[1200,1350,1800,2100,2250,2400,2700,4050]
def capture():
    copytree(PRIOR/'b16e',OUT/'b16e',dirs_exist_ok=True)
    work=OUT/'tests/nes-functional'
    work.mkdir(parents=True,exist_ok=True)
    script(OUT,6000)
    lua=(work/'play1102.lua').read_text()
    lua=lua[:lua.index(' out:write(png,table.concat(shots)')]+""" out:write(png,'END_FIRST_NMI')
end
emu.addEventCallback(function()
 frame=frame+1
 if frame==1150 then
  local a=emu.read(0xfffa,m.nesMemory)+256*emu.read(0xfffb,m.nesMemory)
  emu.addMemoryCallback(function(addr)
   if frame%150<2 or frame%50<2 and frame<2650 then snap(addr) end
  end,emu.callbackType.exec,a,a)
 end
 if frame>=4100 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    (work/'play1102.lua').write_text(lua)
    ref.ROOT=OUT
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/'bandai.nes'
        data=bytearray(rom('z3').read_bytes())
        data[6:11]=bytes([2,0x18,0x50,0,0x20])
        path.write_bytes(data)
        trace=ref.run_script('fight',path,'play1102',OUT,disable_db=True,FRAME=1150,HKROM='false',SU='false',BLANK_NMI='false')
    (OUT/'following').mkdir(exist_ok=True)
    for part in trace.split(b'END_FIRST_NMI')[:-1]:
        row=list(map(int,part.split(b'\n',1)[0].split()))
        n=row[0]
        base=OUT/'following' if n%50 else OUT
        (base/f'f{n-n%50}.trace').write_bytes(part)
        (base/f'f{n-n%50}.png').write_bytes(part[part.index(b'\x89PNG'):])
        if n%50==0:print(n,row[8],row[13],row[17])

def write_masks():
    work=OUT/'masks'
    lua=(OUT/'tests/nes-functional/play1102.lua').read_text()
    lua=lua[:lua.index('local function dump')]+'''emu.addEventCallback(function()
 frame=frame+1
 if frame==2800 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
'''
    lua=lua.replace(' if (a&7)==0 then ctrl=v',""" if frame>=1100 and (a&7)==1 then
 local s=emu.getState()
 out:write(string.format("%d %d %d %02x\\n",frame,s["ppu.scanline"],s["ppu.cycle"],v))
 end
 if (a&7)==0 then ctrl=v""")
    (work/'tests/nes-functional').mkdir(parents=True,exist_ok=True)
    (work/'tests/nes-functional/play1102.lua').write_text(lua)
    ref.ROOT=work
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/'bandai.nes'
        data=bytearray(rom('z3').read_bytes())
        data[6:11]=bytes([2,0x18,0x50,0,0x20])
        path.write_bytes(data)
        trace=ref.run_script('mask',path,'play1102',work,disable_db=True,HKROM='false',SU='false')
    assert b'2700 14 265 00' in trace and b'2703 249 289 1e' in trace
if __name__=='__main__':
    capture()
    write_masks()
