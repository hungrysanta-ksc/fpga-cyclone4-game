"""Capture gameplay from the three fixed1 releases, using temporary save data."""
from prepare_cart1129 import ROOT,Path,crc32,OUT as UX
from play_cart1102 import capture
import probe_surom1085 as ref
import sys
OUT=UX.with_name('nes-cart1136')
PRIOR=UX.with_name('nes-cart1135')
SU=UX.with_name('nes-cart1092')
CARTS={'su':(0x8f,19,13,1),'m5':(0x84,20,13,1)}
GAMES={'hokuto':('su',0xe7a86b78),'herc':('su',0x69ecbeaa),'dqk':('m5',0x3a27a354)}
def rom(key):
    return next(f for f in (Path.home()/'Downloads/fixed1').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def script(path,key,frame,survey):
    lua=(ROOT/'tests/nes-functional/play1102.lua').read_text().replace('@SU@',str(key!='dqk').lower()).replace('@HKROM@','false')
    buttons="start=frame>100 and frame<1200 and frame%121<6,a=frame>200 and (frame<1350 or frame>2100) and frame%33<5,right=frame>=1610 and frame<1860 and frame%30<5,down=frame>=1360 and frame<1600 and frame%55<5"
    if key=='hokuto':buttons=buttons.replace('1610','1660').replace('1860','1920')
    if key=='herc':buttons=buttons.replace('1610','1640').replace('1860','1940')
    if key=='dqk':
        lua=lua[:lua.index('emu.addMemoryCallback(function(a,v)\n bank=v')]+'''local ex={}
regs={3,0,0,0,0,0,0,255}
emu.addMemoryCallback(function(a,v)
 if a==0x5100 then regs[1]=v&3
 elseif a>=0x5102 and a<=0x5104 then regs[a-0x5100]=v&3
 elseif a==0x5105 then regs[5]=v
 elseif a==0x5114 then regs[6]=v
 elseif a==0x5115 then regs[7]=v
 elseif a==0x5116 then bank=v
 elseif a==0x5117 then regs[8]=v
 elseif a>=0x5c00 and regs[4]==2 then ex[a-0x5c00]=v end
end,emu.callbackType.write,0x5100,0x5fff)
'''+lua[lua.index('emu.addEventCallback(function()'):]
        lua=lua.replace(' local png=', ' for i=0,1023 do out:write(string.char(ex[i] or 0)) end\n local png=')
    lua=lua[:lua.index(' local dq=')]+f""" if frame>={frame} then emu.setInput({{up=true}},0);return end
 emu.setInput({{{buttons}}},0)
"""+lua[lua.index('end,emu.eventType.inputPolled)'):]
    if survey:
        lua=lua[:lua.index('local function dump')]+"""emu.addEventCallback(function()
 frame=frame+1
 if frame%150==0 then out:write(emu.takeScreenshot()) end
 if frame>=@END@ then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
""".replace('@END@',str(6600))
    f=path/'tests/nes-functional/play1102.lua'
    f.parent.mkdir(parents=True,exist_ok=True)
    f.write_text(lua)
    ref.ROOT=path

def play(key,frame):
    if not frame:
        script(OUT,key,9999,True)
        data=ref.run_script(key+'-survey',rom(key),'play1102',OUT,disable_db=True)
        sig=b'\x89PNG\r\n\x1a\n'
        for i,img in enumerate(data.split(sig)[1:],1):(OUT/f'{key}{i*150}.png').write_bytes(sig+img)
    else:
        for offset,p in enumerate((OUT,OUT/'following')):
            script(p,key,frame,False)
            capture(key,frame+offset,OUT=p,rom=rom,disable_db=True)

if __name__=='__main__':
    for opt in sys.argv[1:]:
        key,_,frame=opt.partition('=')
        play(key,int(frame or 0))
