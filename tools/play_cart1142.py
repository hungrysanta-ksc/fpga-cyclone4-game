"""Use explicit wiring in private temporary copies only, keeping original game bytes."""
from prepare_cart1142 import *
from play_cart1135 import script,ref
import sys,tempfile
def play(key,n):
    original=rom(key)
    data=original.read_bytes()
    assert data[:16]==bytes.fromhex('4e45531a102000100000000000000000')
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/'bandai.nes'
        h=bytearray(data[:16])
        if key=='z1':h[6:11]=bytes([0xf2,0x98,0,0,0x10])
        else:h[6:11]=bytes([2,0x18,0x50,0,0x20])
        path.write_bytes(h+data[16:])
        script(OUT,n)
        lua=OUT/'tests/nes-functional/play1102.lua'
        s=lua.read_text().replace('frame==4800','frame==6000')
        if n:
            s=s.replace("out:write(png,table.concat(shots),\"BANDAI\",table.concat(history));out:close();emu.stop(0)", """if frame==@FRAME@ then out:write(png,'END_FIRST_NMI')
 else out:write(png,'BANDAI',table.concat(history));out:close();emu.stop(0) end""")
        lua.write_text(s)
        result=ref.run_script(key+'-raw',path,'play1102',OUT,disable_db=True,FRAME=n,HKROM='false',SU='false',BLANK_NMI='false')
        payload,events=result.rsplit(b'BANDAI',1)
        (OUT/(key+'-writes.bin')).write_bytes(events)
        sig=b'\x89PNG\r\n\x1a\n'
        if not n:
            for i,x in enumerate(payload.split(sig)[1:],1):(OUT/f'{key}-{i*150}.png').write_bytes(sig+x)
        else:
            pair=payload.split(b'END_FIRST_NMI')
            assert len(pair)==2
            for i,raw in enumerate(pair):
                base=OUT/'following' if i else OUT
                base.mkdir(exist_ok=True)
                print(raw.split(b'\n',1)[0])
                assert raw.startswith(f'{n+i} '.encode())
                (base/(key+'.trace')).write_bytes(raw)
                (base/(key+'.png')).write_bytes(raw[raw.index(sig):])
        assert original.read_bytes()==data
def split():
    # Record PPU coordinates in an independent boot without overwriting the seed.
    work=OUT/'split'
    script(work,3450)
    lua=work/'tests/nes-functional/play1102.lua'
    src=lua.read_text().replace(' local r=a&15',''' if frame==3450 and a~=0x8008 then
  local s=emu.getState()
  out:write(string.format("%d %d %04x %02x\\n",s["ppu.scanline"],s["ppu.cycle"],a,v))
 end
 local r=a&15''')
    src=src.replace(' if (a&7)==0 then ctrl=v',""" if frame==3450 and (a&7)>=5 and (a&7)<=6 then
  local s=emu.getState()
  out:write(string.format("%d %d %04x %02x\\n",s["ppu.scanline"],s["ppu.cycle"],a,v))
 end
 if (a&7)==0 then ctrl=v""")
    src=src[:src.index('local function dump')]+"""emu.addEventCallback(function()
 frame=frame+1
 if frame==3451 then
  local a=emu.read(0xfffa,m.nesMemory)+256*emu.read(0xfffb,m.nesMemory)
  emu.addMemoryCallback(function()
   out:write(emu.takeScreenshot());out:close();emu.stop(0)
  end,emu.callbackType.exec,a,a)
 end
end,emu.eventType.endFrame)
"""
    lua.write_text(src)
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/'bandai.nes'
        data=bytearray(rom('z3').read_bytes())
        data[6:11]=bytes([2,0x18,0x50,0,0x20])
        path.write_bytes(data)
        trace=ref.run_script('edges',path,'play1102',work,disable_db=True,HKROM='false',SU='false')
    i=trace.index(b'\x89PNG')
    assert trace[i:]==(OUT/'following/z3.png').read_bytes()
    (OUT/'z3-edges.txt').write_bytes(trace[:i])
if __name__=='__main__':
    if sys.argv[1]=='split':split()
    else:play(sys.argv[1],int(sys.argv[2]))
