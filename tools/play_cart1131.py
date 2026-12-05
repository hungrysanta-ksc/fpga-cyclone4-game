"""Collect actual MMC3 writes, mask changes and screenshots for Captain America."""
from prepare_cart1129 import ROOT,Path,crc32,OUT as UX
from play_cart1102 import capture
import probe_surom1085 as ref
import sys

BASE=UX.with_name('nes-cart1102')
OUT=UX.with_name('nes-cart1131')
PRIOR=OUT.with_name('nes-cart1130')
CARTS={'tf':(0x89,17,17,1)}
GAMES={'avengers':('tf',0x85cf16e0)}
def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes4').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def script(path,run=False,frame=0):
    lua=(ROOT/'tests/nes-functional/play1102.lua').read_text().replace('@SU@','false').replace('@HKROM@','false')
    lua=lua[:lua.index(' local dq=')]+""" if frame>=@END@ then emu.setInput({up=true},0);return end
 emu.setInput({start=frame>200 and frame<1100 and frame%101<5,a=frame>260 and frame%40<5,right=frame>1100},0)
""".replace('@END@',str(frame))+lua[lua.index('end,emu.eventType.inputPolled)'):]
    if run:
        lua=lua[:lua.index('local function dump')]+"""emu.addEventCallback(function()
 frame=frame+1
 if frame%30==0 then
  out:write(table.concat({frame,ctrl,mask,table.unpack(regs)},' '),'\\n')
  if frame%150==0 then shots[#shots+1]=emu.takeScreenshot() end
 end
 if frame>=2700 then out:write(table.concat(shots));out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    f=path/'tests/nes-functional/play1102.lua'
    f.parent.mkdir(parents=True,exist_ok=True)
    f.write_text(lua)
    ref.ROOT=path

def survey():
    script(OUT,True,9999)
    data=ref.run_script('display',rom('avengers'),'play1102',OUT)
    sig=b'\x89PNG\r\n\x1a\n'
    head,*shots=data.split(sig)
    (OUT/'masks.txt').write_bytes(head)
    for i,img in enumerate(shots,1):(OUT/f'shot{i*150}.png').write_bytes(sig+img)

def play(frame,key='avengers'):
    for offset,p in enumerate((OUT,OUT/'following')):
        script(p,False,frame)
        capture(key,frame+offset,OUT=p,rom=lambda _:rom('avengers'))

if __name__=='__main__':
    if len(sys.argv)==1:survey()
    else:
        play(int(sys.argv[1]),'intro')
        play(int(sys.argv[2]))
