# SPDX-License-Identifier: MIT
"""Capture live PRG windows and chapter/stage NMI pairs from local cartridges."""
from pathlib import Path
import json,sys,struct,tempfile,shutil
from zlib import crc32
from prepare_boards1340 import OUT,REPO
import probe_surom1085 as ref
from prepare_cart1129 import rom as ux
from play_cart1134 import rom as eagle

CAP=OUT/'captures'
CARTS={'m7':(0x82,19,13,0),'unh':(0xa4,17,13,0)}
GAMES={'toads':('m7',0xca40be7e),'air':('unh',0x8db59be8),'contra':('unh',0xc50a8304),
       'duck':('unh',0x2c0bab06),'twin':('unh',0x9b845d2d)}
CONFIG={'toads':8,'air':8,'contra':9,'duck':15,'twin':9}
FRAMES={'toads':2220,'air':1800,'contra':1200,'duck':2400,'twin':1500}
SCENES={k:k for k in GAMES}


def rom(k):
    p=Path.home()/'Downloads/test/Battletoads v1.0 (K).nes' if k=='toads' else eagle(k) if k=='twin' else ux(k)
    assert crc32(p.read_bytes())==GAMES[k][1]
    return p


def direct(k):
    return k=='toads' or bool(CONFIG[k]&2)


def chip(k):
    return CARTS[GAMES[k][0]][0],(len(rom(k).read_bytes())-16).bit_length()-1,13,CONFIG[k]&1


def controls(game):
    rules='start=frame>=90 and frame<740 and frame%101<6,a=frame>125 and frame%43<6,right=frame>760 and frame%150<85'
    if game=='air':rules='start=frame>100 and frame%157<6 and frame<1350,a=frame>120 and frame%41<6,b=frame>220 and frame%29<6,down=frame>290 and frame<720 and frame%53<4,right=frame>760 and frame%150<85'
    if game=='twin':rules='start=frame>=218 and frame<224,a=frame>210 and frame%39<6,b=frame>1000 and frame%51<6,right=frame>900 and frame%170<75'
    if game=='toads':rules='start=frame>=200 and frame<1950 and frame%97<6,a=frame>200 and frame%47<7,right=frame>1080 and frame%200<140,b=frame>1080 and frame%24<5'
    return 'emu.addEventCallback(function() emu.setInput({'+rules+'},0) end,emu.eventType.inputPolled)\n'


def capture(game):
    folder=CAP/game
    work=folder/'tests/nes-functional'
    work.mkdir(parents=True,exist_ok=True)
    lua=(REPO/'tests/nes-functional/play1102.lua').read_text()
    lua=lua[:lua.index(' bank=v')]+""" regs[1]=v;mir=(v>>4)&1
end,emu.callbackType.write,0x8000,0xffff)
"""+controls(game)+lua[lua.index('local function dump'):]
    lua=lua[:lua.index(' out:write(png,table.concat(shots)')]+""" out:write(png,'END_NMI_1340')
end
local last=-1
emu.addEventCallback(function()
 frame=frame+1
 if frame==30 then
  for _,a in ipairs({@VECTORS@}) do
   emu.addMemoryCallback(function(addr)
    if frame%60<2 and frame~=last then snap(addr);last=frame end
   end,emu.callbackType.exec,a,a)
  end
 end
 if frame>=3600 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    lua=lua.replace(' local s=emu.getState()', ' bank=emu.convertAddress(0x8000,m.nesMemory).address>>14;local s=emu.getState()')
    path=rom(game)
    raw=path.read_bytes()
    vectors=sorted({int.from_bytes(raw[i:i+2],'little') for i in range(16+32762,len(raw),32768)}) if game=='toads' else [int.from_bytes(raw[-6:-4],'little')]
    (work/'capture.lua').write_text(lua.replace('@VECTORS@',','.join(map(str,vectors))))
    ref.ROOT=folder
    data=ref.run_script(game,path,'capture',folder,disable_db=True,FRAME=30,SU='false',BLANK_NMI='false')
    from PIL import Image
    sheet=Image.new('RGB',(1280,720))
    for part in data.split(b'END_NMI_1340')[:-1]:
        n=int(part.split(b' ',1)[0])
        (folder/f'{n}.trace').write_bytes(part)
        png=folder/f'{n}.png'
        png.write_bytes(part[part.index(b'\x89PNG'):])
        i=n//60-1
        if not n%60:sheet.paste(Image.open(png).resize((128,120)),(i%10*128,i//10*120))
    sheet.save(CAP/(game+'-sheet.png'))
    print(game,len(data),flush=True)


def select():
    for game,n in FRAMES.items():
        for i,path in enumerate((CAP,CAP/'following')):
            path.mkdir(exist_ok=True)
            for ext in ('.trace','.png'):
                shutil.copyfile(CAP/game/(str(n+i)+ext),path/(game+ext))


def collect(game, *, get_rom=rom, direct_mode=direct):
    root=OUT/'streams'
    work=root/'tests/nes-functional'
    work.mkdir(parents=True,exist_ok=True)
    lua='local out=assert(io.open(@OUT@,"wb"))\nlocal frame=0\n'+controls(game)+"""
local m=emu.memType.nesMemory
emu.addMemoryCallback(function(a,v)
 out:write(string.pack('<I2I2BB',frame,a,v,emu.read(a,m)))
end,emu.callbackType.write,0x8000,0xffff)
emu.addEventCallback(function()
 out:write(string.pack('<I2I2BB',frame,0,emu.convertAddress(0x8000,m).address>>14,emu.convertAddress(0xc000,m).address>>14))
 frame=frame+1
 if frame>=7212 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    (work/'trace1327.lua').write_text(lua)
    ref.ROOT=root
    raw=get_rom(game).read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        copy=Path(folder)/'latch.nes'
        copy.write_bytes(raw)
        events=ref.run_script(game,copy,'trace1327',root,disable_db=(True))
    is_ax=game=='toads'
    plain=direct_mode(game)
    mask=raw[4]-1
    assert mask in (7,15,31) and (not is_ax or mask==31)
    frames=writes=page=screen=flips=0
    low,high=0,1 if is_ax else mask
    pages=set()
    with (root/(game+'.txt')).open('w') as fp:
        for frame,addr,value,bus in struct.iter_unpack('<HHBB',events):
            assert frame==frames
            if addr:
                offset=(high if addr>=0xc000 else low)*16384+(addr&16383)
                assert addr>=32768 and bus==raw[16+offset],(frame,addr,bus,raw[16+offset])
                page=value if plain else value&bus
                low,high=((page&15)*2,(page&15)*2+1) if is_ax else (page&mask,mask)
                flips+=is_ax and screen!=page>>4&1
                screen=page>>4&1 if is_ax else 0
                pages.add(low)
                writes+=1
            else:
                assert (value,bus)==(low,high),(frame,low,high,value,bus)
                frames+=1
            fp.write(f'{addr} {value} {bus} {low} {high} {screen}\n')
    assert frames==7212 and writes
    return dict(frames=frames,writes=writes,low_pages=sorted(pages),single_screen_changes=flips,direct=bool(plain))


if __name__=='__main__':
    for action in sys.argv[1:] or ['play','select','streams']:
        if action=='play':
            for game in GAMES:capture(game)
        elif action=='select':select()
        elif action=='streams':
            result={}
            for game in GAMES:
                result[game]=collect(game)
                print(game,result[game],flush=True)
            (OUT/'streams/report.json').write_text(json.dumps(result,indent=2))
        else:capture(action)
