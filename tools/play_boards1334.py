# SPDX-License-Identifier: MIT
"""NMI snapshots and mapper bus references. No database overrides."""
from pathlib import Path
from zlib import crc32
from unittest.mock import patch
import sys,json,struct
from prepare_boards1334 import OUT,REPO
from play_cart1102 import capture
from play_cart1159 import controls as jesus_controls
import probe_surom1085 as ref

CAP=OUT/'captures'
CARTS={'m1':(0x85,18,13,1),'su':(0x8f,19,13,1)}
GAMES={'zelda':('m1',0xdf472057),'link':('m1',0x5696ba15),
       'jesus':('su',0x7b93a2a4),'ff':('su',0xd7712479),'hokuto':('su',0xe7a86b78),
       'cocoron':('su',0xc913299c),'herc':('su',0x69ecbeaa),'dragon':('su',0xa1489f3e)}
LEGACY={'dragon','cocoron','herc'}
SAVE={'link':2700,'jesus':5400}
SCENES={g+str(n):g for g,n in SAVE.items()}|{'zelda2550':'zelda'}


def rom(game):
    for directory in ('test','fixed1','nes5','nes6'):
        for f in (Path.home()/'Downloads'/directory).glob('*.nes'):
            if crc32(f.read_bytes())==GAMES[game][1]:return f
    raise FileNotFoundError(game)


def script(game):
    lua=(REPO/'tests/nes-functional/play1102.lua').read_text().replace('@SU@','true')
    if game=='jesus':return jesus_controls(lua,game)
    controls=""" emu.setInput({start=(frame>90 and frame<800 or frame>1350 and frame<2250) and frame%120<5,
  select=frame>=1100 and frame<1250 and frame%50<5,
  a=frame>250 and frame<1000 and frame%63<5, right=frame>=2250 and frame%140<75,
  up=frame>=2250 and frame%140>=75},0)
"""
    if game=='zelda':controls=controls.replace('frame<2250','frame<1600')
    return lua[:lua.index(' local dq=')]+controls+lua[lua.index('end,emu.eventType.inputPolled)'):]


def scene(game,frame):
    key=game+str(frame)
    for i,path in enumerate((CAP,CAP/'following')):
        target=path/'tests/nes-functional/play1102.lua'
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(script(game))
        with patch.object(ref,'ROOT',path):
            capture(key,frame+i,OUT=path,rom=lambda _:rom(game),disable_db=True)


def collect(game):
    root=OUT/'streams'
    work=root/'tests/nes-functional'
    work.mkdir(parents=True,exist_ok=True)
    lua="""local out=assert(io.open(@OUT@,"wb"))
local frame=0
local m=emu.memType
emu.addEventCallback(function()
@CONTROLS@
end,emu.eventType.inputPolled)
emu.addMemoryCallback(function(a,v)
 out:write(string.pack('<I2B',a,v))
end,emu.callbackType.write,0x8000,0xffff)
emu.addEventCallback(function()
 local row=string.pack('<I2',0)
 for i=0,11 do
  local a
  if i<4 then a=emu.convertAddress(0x8000+i*8192,m.nesMemory)
  else a=emu.convertAddress((i-4)*1024,m.nesPpuMemory,emu.cpuType.nes) end
  row=row..string.pack('<I2',a and a.address and a.address>=0 and (a.address>>(i<4 and 13 or 10)) or 65535)
 end
 out:write(row)
 frame=frame+1
 if frame>=7212 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    (work/'trace1334.lua').write_text(lua.replace('@CONTROLS@',script(game).split('end,emu.eventType.inputPolled)')[0].rsplit('emu.addEventCallback(function()',1)[1]))
    with patch.object(ref,'ROOT',root):
        events=ref.run_script(game,rom(game),'trace1334',root,disable_db=True)
    frames=writes=i=0
    prg,chr_pages=set(),set()
    with (root/(game+'.txt')).open('w') as fp:
        while i<len(events):
            addr,=struct.unpack_from('<H',events,i)
            i+=2
            if addr:
                assert addr>=32768
                writes+=1
                print(addr,events[i],file=fp)
                i+=1
            else:
                frames+=1
                banks=struct.unpack_from('<12H',events,i)
                assert 65535 not in banks,(game,frames,banks)
                prg.update(set(banks[:4])-{65535})
                chr_pages.update(set(banks[4:])-{65535})
                print(0,*banks,file=fp)
                i+=24
    _,p,c,_=CARTS[GAMES[game][0]]
    assert i==len(events) and frames==7212 and writes and max(prg)<(1<<(p-13)) and max(chr_pages)<(1<<(c-10))
    return dict(frames=frames,writes=writes,prg8=sorted(prg),chr1=sorted(chr_pages))


if __name__=='__main__':
    if sys.argv[1:]==['streams']:
        result={}
        for game in GAMES:
            result[game]=collect(game)
            print(game,result[game],flush=True)
            (OUT/'streams/report.json').write_text(json.dumps(result,indent=2))
        sys.exit(0)
    for key in sys.argv[1:] or SCENES:
        game=next(g for g in GAMES if key.startswith(g))
        scene(game,int(key[len(game):]))
