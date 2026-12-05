"""Sample the Gun-Dec and Wario gameplay at consecutive NMIs."""
from prepare_cart1115 import ROOT,OUT as BASE,Path,copytree,crc32
import probe_surom1085 as ref
import sys
OUT=BASE.with_name('nes-cart1138')
PRIOR=BASE.with_name('nes-cart1137')
CARTS={'m4lv':(0x98,18,18,1)}
GAMES={'dec':('m4lv',0x406d4c9c),'wood':('m4lv',0x6fccdc0a)}
def rom(key):
    return next(p for p in (Path.home()/'Downloads/nes6').glob('*.nes') if crc32(p.read_bytes())==GAMES[key][1])
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def mask_trace(key,frame,text):
    # A separate boot samples how the game's bottom edge varies over time.
    text=text[:text.index('local function dump')]+"""
emu.addMemoryCallback(function(a,v)
 if frame>=@FRAME@ and (a&7)==1 and (v&24)==0 then
  local s=emu.getState()
  out:write(frame,' ',s['ppu.scanline'],' ',s['ppu.cycle'],' ',v,'\\n')
 end
end,emu.callbackType.write,0x2000,0x3fff)
emu.addEventCallback(function()
 frame=frame+1
 if frame>@FRAME@+90 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    ref.ROOT=OUT
    (OUT/'tests/nes-functional/mask1138.lua').write_text(text)
    ref.run_script(key+'-mask',rom(key),'mask1138',OUT,disable_db=True,
                   FRAME=frame,HKROM='false',SU='false')

def play(key,frame):
    text=(ROOT/'tests/nes-functional/play1102.lua').read_text()
    text=text[:text.index(' local dq=')]+f""" if frame>={frame} then emu.setInput({{up=true}},0);return end
 emu.setInput({{start=frame>120 and frame<1200 and frame%137<5,a=frame>220 and frame%59<5,right=frame>1250 and frame%120<58}},0)
"""+text[text.index('end,emu.eventType.inputPolled)'):]
    # Keep the checkpoint and the following picture in the same boot.
    # Independent runs can diverge before Round 1.
    text=text.replace('out:write(png,table.concat(shots));out:close();emu.stop(0)',"""
 if frame==@FRAME@ then
  out:write(png,'END_FIRST_NMI')
 else
  out:write(png);out:close();emu.stop(0)
 end""")
    text=text.replace(' if frame%150==0 then shots[#shots+1]=emu.takeScreenshot() end','')
    ref.ROOT=OUT
    file=OUT/'tests/nes-functional/play1102.lua'
    file.parent.mkdir(parents=True,exist_ok=True)
    file.write_text(text)
    raw=ref.run_script(key+'-raw',rom(key),'play1102',OUT,disable_db=True,
                       FRAME=frame,HKROM='false',SU='false',BLANK_NMI=str(key=='wood').lower())
    if key=='wood':mask_trace(key,frame,text)
    first,second=raw.split(b'END_FIRST_NMI')
    for i,data in enumerate((first,second)):
        path=OUT/'following' if i else OUT
        path.mkdir(exist_ok=True)
        assert data.startswith(f'{frame+i} '.encode())
        print(key,data.split(b'\n',1)[0])
        (path/(key+'.trace')).write_bytes(data)
        (path/(key+'.png')).write_bytes(data[data.index(b'\x89PNG\r\n\x1a\n'):])
if __name__=='__main__':
    for arg in sys.argv[1:]:
        k,n=arg.split('=')
        play(k,int(n))
