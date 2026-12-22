# SPDX-License-Identifier: MIT
"""Capture live PRG windows and chapter/stage NMI pairs from local cartridges."""
from pathlib import Path
import json,sys,struct,tempfile,shutil
from zlib import crc32
from prepare_boards1343 import OUT,REPO
import probe_surom1085 as ref
from prepare_cart1111 import rom as friday_rom
from prepare_cart1127 import rom as moai_rom
from play_cart1130 import rom as city_rom
from play_cart1146 import rom as shen_rom,pulses,pad

CAP=OUT/'captures'
CARTS={'cn128':(0x9b,15,17,1),'m3':(0x81,15,15,1),'cd11':(0xaf,17,17,1)}
GAMES={'friday':('cn128',0x38dcf231),'moai':('m3',0x4a958fc4),'tetris':('m3',0x6118313f),
       'city':('m3',0xd6aa21b6),'shen':('cd11',0x0856abdb)}
CONFIG={'friday':17,'moai':25,'tetris':25,'city':9,'shen':0}
FRAMES={'friday':2400,'moai':1200,'tetris':1200,'city':840,'shen':1800}
SCENES={k:k for k in GAMES}


def rom(k):
    p=(friday_rom if k=='friday' else shen_rom if k=='shen' else city_rom if k=='city' else moai_rom)(k)
    assert crc32(p.read_bytes())==GAMES[k][1]
    return p


def reference(game,work):
    # Reflect the two existing header corrections in a private emulator copy.
    data=bytearray(rom(game).read_bytes())
    if game in ('city','tetris'):data[6]=0x31
    # Legacy CNROM is conflict-enabled in the ARM loader. Explicitly
    # select that electrical mode in Mesen's private reference header.
    if game not in ('shen','friday'):data[7:9]=bytes((8,32))
    p=work/(game+'.nes')
    p.write_bytes(data)
    return p


def chip(k):
    return (0x81,15,14,1) if k=='city' else CARTS[GAMES[k][0]]


def controls(game):
    if game=='shen':
        rules=','.join(f'{k}=frame>={start} and frame<{stop} and frame%{p}>={a} and frame%{p}<{b}'
                       for k,(_,start,stop,p,a,b) in pulses(game).items())
    elif game=='friday':
        rules='start=frame>=90 and frame<740 and frame%101<6,a=frame>125 and frame%43<6,right=frame>760 and frame%150<85'
    else:
        rules='start=frame>=90 and frame<110 and frame%101<6,a=frame>125 and frame%43<6,right=frame>760 and frame%150<85'
    return 'emu.addEventCallback(function() emu.setInput({'+rules+'},0) end,emu.eventType.inputPolled)\n'


def capture(game):
    folder=CAP/game
    work=folder/'tests/nes-functional'
    work.mkdir(parents=True,exist_ok=True)
    lua=(REPO/'tests/nes-functional/play1102.lua').read_text()
    lua=lua[:lua.index(' bank=v')]+""" regs[1]=v;mir=(v>>4)&1
end,emu.callbackType.write,0x8000,0xffff)
"""+controls(game)+lua[lua.index('local function dump'):]
    lua=lua[:lua.index(' out:write(png,table.concat(shots)')]+""" out:write(png,'END_NMI_1343')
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
    lua=lua.replace(' local s=emu.getState()', ' bank=emu.convertAddress(0x8000,m.nesMemory).address>>15;regs[7]=emu.convertAddress(0,m.nesPpuMemory,emu.cpuType.nes).address>>13;local s=emu.getState()')
    temp=tempfile.TemporaryDirectory()
    path=reference(game,Path(temp.name))
    raw=path.read_bytes()
    vectors=sorted({int.from_bytes(raw[i:i+2],'little') for i in range(16+32762,16+raw[4]*16384,32768)})
    (work/'capture.lua').write_text(lua.replace('@VECTORS@',','.join(map(str,vectors))))
    ref.ROOT=folder
    data=ref.run_script(game,path,'capture',folder,disable_db=True,FRAME=30,SU='false',BLANK_NMI='false')
    temp.cleanup()
    from PIL import Image
    sheet=Image.new('RGB',(1280,720))
    for part in data.split(b'END_NMI_1343')[:-1]:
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


def collect(game):
    root=OUT/'streams'
    work=root/'tests/nes-functional'
    work.mkdir(parents=True,exist_ok=True)
    lua='local out=assert(io.open(@OUT@,"wb"))\nlocal frame=0\n'+controls(game)+"""
local m=emu.memType.nesMemory
emu.addMemoryCallback(function(a,v)
 out:write(string.pack('<I2I2BB',frame,a,v,emu.read(a,m)))
end,emu.callbackType.write,0x8000,0xffff)
emu.addEventCallback(function()
 out:write(string.pack('<I2I2BB',frame,0,emu.convertAddress(0x8000,m).address>>15,emu.convertAddress(0,emu.memType.nesPpuMemory,emu.cpuType.nes).address>>13))
 frame=frame+1
 if frame>=7212 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    (work/'trace1327.lua').write_text(lua)
    ref.ROOT=root
    raw=rom(game).read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        copy=reference(game,Path(folder))
        events=ref.run_script(game,copy,'trace1327',root,disable_db=(True))
    cd=game=='shen'
    mask=raw[5]-1
    frames=writes=prg=chr_page=0
    pages=set()
    with (root/(game+'.txt')).open('w') as fp:
        for frame,addr,value,bus in struct.iter_unpack('<HHBB',events):
            assert frame==frames
            if addr:
                off=prg*32768+(addr&32767)
                assert addr>=32768 and bus==raw[16+off],(frame,addr,bus,raw[16+off])
                page=value&bus
                prg,chr_page=(page&3,page>>4) if cd else (0,page&mask)
                writes+=1
            else:
                assert (value,bus)==(prg,chr_page),(frame,prg,chr_page,value,bus)
                frames+=1
            pages.add((prg,chr_page))
            fp.write(f'{addr} {value} {bus} {prg} {chr_page}\n')
    assert frames==7212 and writes
    return dict(frames=frames,writes=writes,pages=sorted(pages))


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
