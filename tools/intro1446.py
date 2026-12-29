# SPDX-License-Identifier: MIT
"""Private Mesen inputs to reset-independent 1446 screen capture checks."""
import struct
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
import sys
from play_cart1445 import ref, REPO, rom
import scene_cart1445 as scene

OUT=REPO.parent/'probes/nes-window1446/intro'
INPUT={'gim':'','lag':'a=frame>240 and frame%23<4,start=frame>145 and frame%109<5'}

TALK=('a=frame>240 and (frame<6720 or frame>6780) and frame%23<4,'
      'start=frame>145 and frame<5500 and frame%109<5,up=frame>6750 and frame<6774')

def prepare():
    src=(REPO/'tests/nes-functional/play1102.lua').read_text()
    start=src.index(' local dq=')
    src=src[:start]+' emu.setInput({@BUTTONS@},0)\n'+src[src.index('end,emu.eventType.inputPolled)',start):]
    src=src.replace('local m=emu.memType','''local m=emu.memType
local history,writes={},{}
local captured=nil
emu.addMemoryCallback(function(a,v)
 if a>=0x8000 then history[#history+1]=string.pack("<I2I2B",frame,a,v) end
end,emu.callbackType.write,0x8000,0xffff)
emu.addMemoryCallback(function(a,v)
 if frame>=@FRAME@-1 and a%8~=4 then
  local s=emu.getState()
  writes[#writes+1]=string.format("%d %d %d %04x %02x",frame,s['ppu.scanline'],s['ppu.cycle'],a,v)
 end
end,emu.callbackType.write,0x2000,0x3fff)''')
    src=src.replace(' if frame<@FRAME@',' if captured or frame<@FRAME@')
    src=src.replace(' local png=emu.takeScreenshot()\n out:write(png,table.concat(shots));out:close();emu.stop(0)', ''' captured=frame
 out:write(string.rep(string.char(0),1024),'HISTORY',table.concat(history),'ENDHISTORY')''')
    src=src.replace(' if frame%150==0 then shots[#shots+1]=emu.takeScreenshot() end', ''' if captured and frame<=captured+2 then
  local n=emu.getMemorySize(m.nesChrRam)
  out:write(string.pack('<I4',n))
  dump(m.nesChrRam,n)
 end
 if captured and frame==captured+2 then
  out:write(table.concat(writes,'\\n'),emu.takeScreenshot());out:close();emu.stop(0)
 end''')
    scripts=OUT/'tests/nes-functional'
    scripts.mkdir(parents=True,exist_ok=True)
    (scripts/'intro.lua').write_text(src)

def collect(tag):
    key=tag[:3]
    n=int(tag[3:])
    folder=OUT/tag
    folder.mkdir(exist_ok=True,parents=True)
    ref.ROOT=OUT
    data=ref.run_script(tag,rom(key),'intro',folder,disable_db=True,FRAME=n,
          HKROM='false',SU='false',BLANK_NMI='false',BUTTONS=TALK if key=='lag' and n>=6750 else INPUT[key])
    # 1445's scene.snapshot() expects this subdirectory regardless of
    # input time. The outer tag and first field in state record the true NMI.
    target=folder/'ref'/(key+('7800' if key=='lag' else '3000'))
    target.mkdir(parents=True,exist_ok=True)
    state,other=data.split(b'HISTORY',1)
    events,rest=other.split(b'ENDHISTORY',1)
    for i in (1,2):
        length,=struct.unpack_from('<I',rest)
        assert length==(8192 if key=='lag' else 0)
        if length:
            (folder/f'chr{i}.bin').write_bytes(rest[4:4+length])
        rest=rest[4+length:]
    writes,png=rest.split(b'\x89PNG',1)
    assert int(state.split(b' ',1)[0])==n, 'NMI missed requested frame'
    (target/'state').write_bytes(state)
    (target/'events').write_bytes(events)
    (folder/'ppumask.txt').write_bytes(writes)
    (folder/(key+'-next.png')).write_bytes(b'\x89PNG'+png)
    print(tag,state.splitlines()[0],flush=True)

def seed(tag):
    key=tag[:3]
    folder=OUT/tag
    with patch.multiple(scene,OUT=folder,working=lambda _:folder):
        state=scene.snapshot(key)
    dest=OUT/(tag+'.bin')
    if dest.exists():assert dest.read_bytes()==state, tag
    else:dest.write_bytes(state)
    if key=='lag':
        original=state[1800:9992]
        for i in (1,2):
            later=(folder/f'chr{i}.bin').read_bytes()
            assert len(later)==len(original)
            print(tag,'endFrame+',i,'changed CHR bytes',sum(a!=b for a,b in zip(original,later)))
    return state

def compare(tag):
    """Check per-index color classes, independently of RGB brightness."""
    from collections import defaultdict,Counter
    from PIL import Image
    key=tag[:3]
    pinfile=OUT.parent/'captures'/tag/(key+'-pins.txt')
    with Image.open(OUT/tag/(key+'-next.png')) as image:
        assert image.size==(256,240)
        rgb=image.convert('RGB')
    pixels=defaultdict(Counter)
    rows=[]
    for _,bits,y,x,c in map(bytes.split,pinfile.read_bytes().splitlines()):
        y,x=int(y,16),int(x,16)-2
        if 8<=y<232 and 0<=x<256:
            code=int(c,16)
            color=rgb.getpixel((x,y))
            pixels[code][color]+=1
            rows.append((x,y,code,color))
    assert len(rows)==57344 and len(pixels)>1
    canonical={k:v.most_common(1)[0][0] for k,v in pixels.items()}
    mismatch=Counter(y for x,y,c,color in rows if color!=canonical[c])
    print(tag,len(rows),len(canonical),'colors, different pixels by scanline',dict(sorted(mismatch.items())))
    return sum(mismatch.values())

if __name__=='__main__':
    tags=sys.argv[2:] or ['gim360','lag1260','lag6900']
    if sys.argv[1]=='ref':
        prepare()
        with ThreadPoolExecutor(3) as pool:list(pool.map(collect,tags))
        for tag in tags:seed(tag)
    elif sys.argv[1]=='compare':
        differences={tag:compare(tag) for tag in tags}
        if any(differences.values()):raise SystemExit(differences)
    else:raise ValueError('expected ref or compare')
