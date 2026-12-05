"""Capture Bandai register and serial traffic during actual Knight Gundam gameplay."""
from play_cart1134 import ROOT,Path,crc32,OUT as PRIOR
from play_cart1102 import capture
import probe_surom1085 as ref
import sys
OUT=PRIOR.with_name('nes-cart1135')
CARTS={'b159':(0xa9,18,17,1)}
GAMES={'knight':('b159',0xfea7de5c)}
def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes4').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def script(path,frame):
    lua=(ROOT/'tests/nes-functional/play1102.lua').read_text()
    lua=lua[:lua.index(' local dq=')]+""" if frame>=@END@ then emu.setInput({up=true},0);return end
 emu.setInput({start=frame>140 and frame<1700 and frame%111<6,a=frame>220 and frame%31<5,
 right=frame>1950 and frame%300<90,down=frame>2200 and frame%300>200},0)
""".replace('@END@',str(frame or 9999))+lua[lua.index('end,emu.eventType.inputPolled)'):]
    lua=lua[:lua.index(' bank=v')]+""" local r=a&15
 if r<8 then regs[1+r]=v elseif r==8 then bank=v&15 elseif r==9 then mir=v&3
 elseif r==10 then irq=v&1 elseif r==11 then latch=v elseif r==12 then ram=v end
 history[#history+1]=string.pack('<I2I2B',frame,a,v)
"""+lua[lua.index('end,emu.callbackType.write,0x8000'):]
    lua=lua.replace('local shots={}', "local shots,history={},{};mir=1;regs={0,0,0,0,0,0,0,0}")
    lua=lua.replace('out:write(png,table.concat(shots))','out:write(png,table.concat(shots),"BANDAI",table.concat(history))')
    if not frame:
        lua=lua[:lua.index('local function dump')]+"""emu.addEventCallback(function()
 frame=frame+1
 if frame%150==0 then out:write(emu.takeScreenshot()) end
 if frame==4800 then out:write("BANDAI",table.concat(history));out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    f=path/'tests/nes-functional/play1102.lua'
    f.parent.mkdir(parents=True,exist_ok=True)
    f.write_text(lua)
    ref.ROOT=path

def play(frame):
    if not frame:
        script(OUT,0)
        data=ref.run_script('survey',rom('knight'),'play1102',OUT,HKROM='false',SU='false')
        sig=b'\x89PNG\r\n\x1a\n'
        data,history=data.rsplit(b'BANDAI',1)
        (OUT/'writes.bin').write_bytes(history)
        for i,img in enumerate(data.split(sig)[1:],1):(OUT/f'shot{i*150}.png').write_bytes(sig+img)
    else:
        for i,path in enumerate((OUT,OUT/'following')):
            script(path,frame)
            capture('knight',frame+i,OUT=path,rom=rom)
if __name__=='__main__':play(int(sys.argv[1]) if len(sys.argv)>1 else 0)
