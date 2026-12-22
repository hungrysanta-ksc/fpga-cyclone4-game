# SPDX-License-Identifier: MIT
"""NMI snapshots and mapper bus references. No database overrides."""
from pathlib import Path
from zlib import crc32
from unittest.mock import patch
import sys,json,struct
from prepare_boards1337 import OUT,REPO
from play_cart1102 import capture
import probe_surom1085 as ref

CAP=OUT/'captures'
CARTS={'m10':(0x7e,18,17,0),'m190':(0x7f,18,17,0)}
GAMES={'gaiden':('m10',0x7c1cf5fe),'goo':('m190',0x12332a62)}
SAVE={'gaiden':4200,'goo':1050}
SCENES={g+str(n):g for g,n in SAVE.items()}


def rom(game):
    for directory in ('test','fixed1','nes5','nes6'):
        for f in (Path.home()/'Downloads'/directory).glob('*.nes'):
            if crc32(f.read_bytes())==GAMES[game][1]:return f
    raise FileNotFoundError(game)


def script(game):
    lua=(REPO/'tests/nes-functional/play1102.lua').read_text().replace('@SU@','true')
    controls=""" emu.setInput({start=frame>90 and frame<1120 and frame%103<5,
  a=frame>180 and frame%41<5, right=@MOVE@ and frame>620 and frame%180<95},0)
""".replace('@MOVE@',str(game=='goo').lower())
    init="""local regs={0,1,2,3,0,3,0,0}
local m=emu.memType
"""
    writes=""" if a&0x2000~=0 then regs[1+(a&3)]=v&63
 else regs[5]=(v&7)|((a>>11)&8) end
"""
    if game=='gaiden':
        init=init.replace('0,1,2,3','0,0,0,0')
        writes=""" local p=a>>12
 if p==10 then regs[5]=v&15
 elseif p>=11 and p<=14 then regs[p-10]=v&31
 elseif p==15 then regs[7]=v&1 end
"""
        lua=lua.replace(" local s=emu.getState()", """ local s=emu.getState()
 for i=0,1 do
  local page=emu.convertAddress(i*4096,m.nesPpuMemory,emu.cpuType.nes).address>>12
  assert(page==regs[1+i*2] or page==regs[2+i*2])
  if page==regs[2+i*2] then regs[6]=regs[6]|(1<<i)
  else regs[6]=regs[6]&(~(1<<i)) end
 end""")
    lua=lua[:lua.index('local regs=')]+init+'local shots={}\n'+lua[lua.index('emu.addMemoryCallback'):]
    lua=lua[:lua.index(' bank=v')]+writes+lua[lua.index('end,emu.callbackType.write,0x8000'):]
    return lua[:lua.index(' local dq=')]+controls+lua[lua.index('end,emu.eventType.inputPolled)'):]


def scene(game,frame):
    key=game+str(frame)
    for i,path in enumerate((CAP,CAP/'following')):
        target=path/'tests/nes-functional/play1102.lua'
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(script(game))
        with patch.object(ref,'ROOT',path):
            capture(key,frame+i,OUT=path,rom=lambda _:rom(game),disable_db=True)


def collect(game,latches=False):
    root=OUT/('latches' if latches else 'streams')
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
    if latches:
        assert game=='gaiden'
        lua=lua.replace('local m=emu.memType',"""local m=emu.memType
for _,base in ipairs({0xfd8,0xfe8,0x1fd8,0x1fe8}) do
 emu.addMemoryCallback(function(a,v)
  out:write(string.pack('<I2B',a,v))
 end,emu.callbackType.read,base,base+7,emu.cpuType.nes,m.nesPpuMemory)
end""")
    (work/'trace1337.lua').write_text(lua.replace('@CONTROLS@',script(game).split('end,emu.eventType.inputPolled)')[0].rsplit('emu.addEventCallback(function()',1)[1]))
    with patch.object(ref,'ROOT',root):
        events=ref.run_script(game,rom(game),'trace1337',root,disable_db=True)
    frames=writes=reads=i=0
    prg,chr_pages=set(),set()
    with (root/(game+'.txt')).open('w') as fp:
        while i<len(events):
            addr,=struct.unpack_from('<H',events,i)
            i+=2
            if addr:
                if addr>=32768:writes+=1
                else:
                    assert latches and (addr&0xff8) in (0xfd8,0xfe8)
                    reads+=1
                print(addr,events[i],file=fp)
                i+=1
            else:
                frames+=1
                banks=struct.unpack_from('<12H',events,i)
                assert 65535 not in banks or frames<20,(game,frames,banks)
                prg.update(set(banks[:4])-{65535})
                chr_pages.update(set(banks[4:])-{65535})
                print(0,*banks,file=fp)
                i+=24
    _,p,c,_=CARTS[GAMES[game][0]]
    assert i==len(events) and frames==7212 and writes and max(prg)<(1<<(p-13)) and max(chr_pages)<(1<<(c-10))
    return dict(frames=frames,writes=writes,latch_reads=reads,prg8=sorted(prg),chr1=sorted(chr_pages))


if __name__=='__main__':
    if sys.argv[1:]==['latches']:
        report=collect('gaiden',True)
        (OUT/'latches/report.json').write_text(json.dumps(report,indent=2))
        print(report)
        sys.exit(0)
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
