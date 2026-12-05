"""Collect gameplay NMI pairs from unmodified Twin Eagle and Cocoron."""
from prepare_cart1129 import ROOT,Path,crc32,OUT as UX
from play_cart1102 import capture
import probe_surom1085 as ref
import sys
OUT=UX.with_name('nes-cart1134')
PRIOR=UX.with_name('nes-cart1133')
SU=UX.with_name('nes-cart1092')
CARTS={'unh':(0xa4,17,13,0),'su':(0x8f,19,13,1)}
GAMES={'twin':('unh',0x9b845d2d),'cocoron':('su',0xc913299c)}
def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes5').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def script(path,key,frame,survey):
    lua=(ROOT/'tests/nes-functional/play1102.lua').read_text().replace('@SU@',str(key=='cocoron').lower()).replace('@HKROM@','false')
    buttons="""start=frame>=218 and frame<224,a=frame>210 and frame%39<6,b=frame>1000 and frame%51<6,right=frame>900 and frame%170<75""" if key=='twin' else """start=frame>130 and frame<2700 and frame%157<6,a=frame>200 and frame%37<5,b=frame>3000 and frame%59<6,right=frame>2600 and frame%180<85"""
    lua=lua[:lua.index(' local dq=')]+f""" if frame>={frame} then emu.setInput({{up=true}},0);return end
 emu.setInput({{{buttons}}},0)
"""+lua[lua.index('end,emu.eventType.inputPolled)'):]
    if survey:
        lua=lua[:lua.index('local function dump')]+"""emu.addEventCallback(function()
 frame=frame+1
 if frame%150==0 then out:write(emu.takeScreenshot()) end
 if frame>=@END@ then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
""".replace('@END@',str(2400 if key=='twin' else 4500))
    f=path/'tests/nes-functional/play1102.lua'
    f.parent.mkdir(parents=True,exist_ok=True)
    f.write_text(lua)
    ref.ROOT=path

def play(key,frame):
    if not frame:
        script(OUT,key,9999,True)
        data=ref.run_script(key+'-survey',rom(key),'play1102',OUT)
        sig=b'\x89PNG\r\n\x1a\n'
        for i,img in enumerate(data.split(sig)[1:],1):(OUT/f'{key}{i*150}.png').write_bytes(sig+img)
    else:
        for offset,p in enumerate((OUT,OUT/'following')):
            script(p,key,frame,False)
            capture(key,frame+offset,OUT=p,rom=rom)

if __name__=='__main__':
    for opt in sys.argv[1:]:
        key,_,frame=opt.partition('=')
        play(key,int(frame or 0))
