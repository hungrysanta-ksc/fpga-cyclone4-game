# SPDX-License-Identifier: MIT
"""Run both MMC5 PRG sizes from power-on without database overrides."""
import sys,struct,json
from zlib import crc32
import play_cart1136 as large
import play_cart1151 as small
from prepare_boards1338 import OUT
from play_cart1102 import capture
import probe_surom1085 as ref

CAP=OUT/'captures'
CARTS={'m5':large.CARTS['m5'],**small.CARTS}
GAMES={'dqk':large.GAMES['dqk'],**small.GAMES}
SCENES={'dq337':'dq3','dqk':'dqk'}
FRAMES={'dq337':2220,'dqk':4802}


def rom(game):
    return (small if game=='dq3' else large).rom(game)


def scene(key):
    game=SCENES[key]
    frame=FRAMES[key]
    for i,path in enumerate((CAP,CAP/'following')):
        large.script(path,'dqk',frame,False)
        script=path/'tests/nes-functional/play1102.lua'
        if game=='dq3':script.write_text(small.controls(script.read_text(),game))
        capture(key,frame+i,OUT=path,rom=lambda _:rom(game),disable_db=True)


def paired(key):
    """Capture the next picture in the same emulator process as its NMI seed."""
    root=OUT/'paired'
    game=SCENES[key]
    frame=FRAMES[key]
    large.script(root,'dqk',4802,False)
    fn=root/'tests/nes-functional/play1102.lua'
    lua=fn.read_text()
    if game=='dq3':lua=small.controls(lua,game)
    lua=lua.replace('local function snap(a)', 'local first=nil\nlocal function snap(a)')
    lua=lua.replace(' out:write(table.concat({frame,a,', """ if first and frame<=first then return end
 out:write(table.concat({frame,a,""")
    lua=lua.replace('out:write(png,table.concat(shots));out:close();emu.stop(0)',"""
 out:write(png)
 if not first then
  first=frame
  out:write("FRAME1338NEXT")
 else
  out:close();emu.stop(0)
 end""")
    fn.write_text(lua)
    data=ref.run_script(key+'-pair',rom(game),'play1102',root,disable_db=True,FRAME=frame,BLANK_NMI='false')
    a,b=data.split(b'FRAME1338NEXT')
    assert [int(x.split(b' ',1)[0]) for x in (a,b)]==[frame,frame+1]
    (root/'following').mkdir(exist_ok=True)
    for path,raw in [(root,a),(root/'following',b)]:
        (path/(key+'.trace')).write_bytes(raw)
        (path/(key+'.png')).write_bytes(raw[raw.index(b'\x89PNG'):])
    from test_cart1102 import seed
    same=seed(key,OUT=root)==seed(key,OUT=CAP)
    print(root.name,key,same,b==(CAP/'following'/(key+'.trace')).read_bytes(),flush=True)


def stream(game):
    root=OUT/'streams'/game
    large.script(root,'dqk',4802,False)
    fn=root/'tests/nes-functional/play1102.lua'
    lua=fn.read_text()
    if game=='dq3':lua=small.controls(lua,game)
    controls=lua[lua.index('emu.addEventCallback(function()'):lua.index('local function dump')]
    fn.write_text("""local out=assert(io.open(@OUT@,"wb"))
local frame=0
"""+controls+"""
emu.addMemoryCallback(function(a,v)
 out:write(string.pack('<I2B',a,v))
end,emu.callbackType.write,0x5100,0x5117)
emu.addEventCallback(function()
 local r=string.pack('<I2',0)
 for i=0,3 do
  local p=emu.convertAddress(0x8000+i*8192,emu.memType.nesMemory)
  local mapped=p and p.address and p.address>=0 and p.memType==emu.memType.nesPrgRom
  r=r..string.char(mapped and (p.address>>13) or 255)
 end
 out:write(r)
 frame=frame+1
 if frame>=7212 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
""")
    data=ref.run_script(game,rom(game),'play1102',root,disable_db=True)
    i=writes=frames=windows=0
    seen=set()
    with (root/'bus.txt').open('w') as f:
        while i<len(data):
            a=struct.unpack_from('<H',data,i)[0]
            i+=2
            if a:
                assert 0x5100<=a<=0x5117
                print(a,data[i],file=f)
                writes+=1
                i+=1
            else:
                banks=data[i:i+4]
                seen.update(set(banks)-{255})
                windows+=4-banks.count(255)
                print(0,*banks,file=f)
                frames+=1
                i+=4
    assert frames==7212 and writes and windows>=frames and max(seen)==(1<<(CARTS[GAMES[game][0]][1]-13))-1,(frames,writes,windows,seen)
    (root/'report.json').write_text(json.dumps(dict(frames=frames,writes=writes,prg8=sorted(seen),windows=windows)))
    print(game,frames,writes,windows,flush=True)


if __name__=='__main__':
    for key in sys.argv[1:] or [*SCENES,'pair-dq337','stream-dq3','stream-dqk']:
        if key.startswith('stream-'):stream(key[7:])
        elif key.startswith('pair-'):paired(key[5:])
        else:scene(key)
