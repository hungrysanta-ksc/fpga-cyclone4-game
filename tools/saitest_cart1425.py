# SPDX-License-Identifier: MIT
"""Observe the first collision and replay occupancy signatures in RTL.

Run 'capture control' on the Mesen host. Run 'phase sai spartan' under Questa.
"""
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch
import probe_surom1085 as ref
from play_cart1424 import OUT as PREV, rom
from sai_cart1425 import OUT, TRIAL

INPUT = 'start=f>=90 and f<560 and f%109<5,right=f>=650'
LUA = """local out=assert(io.open(@OUT@,"wb"))
local f,ctrl,mask=0,0,0
local chr={}
for i=0,7 do chr[i]=0 end
local m=emu.memType
emu.addMemoryCallback(function(a,v)
 if a&7==0 then ctrl=v elseif a&7==1 then mask=v end
end,emu.callbackType.write,0x2000,0x3fff)
emu.addMemoryCallback(function(a,v)
 local i=((a>>12)-10)*2+((a>>1)&1)
 local s=(a&1)*4
 chr[i]=(chr[i]&(~(15<<s)))|((v&15)<<s)
end,emu.callbackType.write,0xa000,0xdfff)
emu.addEventCallback(function() emu.setInput({@INPUT@},0) end,emu.eventType.inputPolled)
local function put(kind,n)
 local b={}
 for i=0,n-1 do b[#b+1]=string.char(emu.read(i,kind)) end
 out:write(table.concat(b))
end
emu.addEventCallback(function()
 f=f+1
 if f>=@LO@ then
  out:write(string.pack('<I2BB',f,ctrl,mask))
  for i=0,7 do out:write(string.char(chr[i])) end
  put(m.nesSpriteRam,256)
  put(m.nesPaletteRam,32)
  put(m.nesInternalRam,2048)
  local im=""
  if f%@STEP@==0 or (f>=@IMLO@ and f<=@IMHI@) then im=emu.takeScreenshot() end
  out:write(string.pack('<I4',string.len(im)))
  out:write(im)
 end
 if f==@HI@ then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""


def occupancy(oam):
    # Every 16th row, eight slots maximum. Real fetches follow hardware
    # sprite evaluation. The same 8x16 OAM may rotate every field.
    return sum(min(8, sum(top < row <= top + 16 for top in oam[::4])) for row in range(8, 232, 16))


def capture(game='sai'):
    folder = OUT/'tests/nes-functional'
    folder.mkdir(parents=True, exist_ok=True)
    (folder/'trace.lua').write_text(LUA)
    raw = OUT/('r' if game=='sai' else 'spartan')
    raw.mkdir(exist_ok=True)
    with patch.object(ref,'ROOT',OUT):
        data=ref.run_script(game,rom(game),'trace',raw,disable_db=True,INPUT=INPUT,
                            LO=420,HI=1450,STEP=40,IMLO=804,IMHI=810)
    pos=0
    frames=[]
    while pos<len(data):
        row=data[pos:pos+2348]
        f=struct.unpack_from('<H',row)[0]
        assert f==len(frames)+420
        frames.append(row)
        size=struct.unpack_from('<I',data,pos+2348)[0]
        pos+=2352
        if size:(raw/f'{f}.png').write_bytes(data[pos:pos+size])
        pos+=size
    assert pos==len(data) and len(frames)==1031
    (raw/'frames').write_bytes(b''.join(frames))
    print(analyse() if game=='sai' else control(),flush=True)


def analyse():
    data=(OUT/'r/frames').read_bytes()
    assert len(data)==1031*2348
    rows=[]
    for i in range(1031):
        row=data[2348*i:2348*(i+1)]
        f,ctrl,mask=struct.unpack_from('<HBB',row)
        assert f==420+i and ctrl&32 and mask&24==24
        oam=row[12:268]
        actor=sum(192<=tile<250 and attr&3==0 and 112<=x<=144 and 80<top<232
                  for top,tile,attr,x in struct.iter_unpack('4B',oam))
        rows.append([f,occupancy(oam),actor])
    scene=[r for r in rows if 760<=r[0]<900]
    assert all(a==(0 if 806<=f<=868 and not (f&1) else 6) for f,_,a in scene)
    assert len({data[i*2348+284:i*2348+300] for i in range(806-420,870-420)})==1
    hit=[r for r in scene if 806<=r[0]<870]
    counts=[sorted({s for f,s,a in hit if (f&1)==parity}) for parity in (0,1)]
    summary=dict(first=806,last=869,period=2,visible=32,missing=32,slots=counts)
    (OUT/'r/oam.json').write_text(json.dumps(dict(summary=summary,frames=rows)))
    return summary


def control():
    """Negative control. In the first Spartan level the same gate stays open."""
    data=(OUT/'spartan/frames').read_bytes()
    assert len(data)==1031*2348
    groups=[]
    for i in range(1031):
        row=data[2348*i:2348*(i+1)]
        f,ctrl,mask=struct.unpack_from('<HBB',row)
        assert f==420+i and (ctrl&32 or not mask&24)
        groups.append(occupancy(row[12:268]) if mask&24 else 0)
    for period in range(1,5):
        for offset in range(period):
            # Necessary condition for blocking any scheduled admission
            # is 7 prior starts with a persistent adjacent field delta.
            streak=0
            for i in range(2,len(groups)):
                diff=(groups[i-1]-groups[i-2])%16
                if not 5<=diff<=11:streak=0
                elif (i-offset)%period==0:
                    streak+=1
                    assert streak<=7 or period%2
    return dict(frames=len(groups),schedules=10,blocked=0)


def phase(trial):
    from loader_cart1102 import run
    analyse()
    folder=OUT/trial
    guard=Path(__file__).with_name('sai_cart1425.sv').read_text()
    assert (folder/'jh/nes_live_joint.sv').read_text().endswith(guard)
    rows=json.loads((OUT/'r/oam.json').read_bytes())['frames']
    marks='\n'.join(f"slots[{f}]={n}; hero[{f}]={int(a>0)};" for f,n,a in rows)
    tb=Path(__file__).with_suffix('.sv').read_text().replace('@MARKS@',marks)
    return run('phase',folder,'tb_phase1425',guard+'\n'+tb,'',OUT=folder)


def gameplay(game,trial):
    from test_cart1102 import run
    from jhtest_cart1424 import setup
    root=OUT/trial
    key=game+'1200'
    cap=PREV/'ref'/key
    (root/(key+'.trace')).write_bytes((cap/'state').read_bytes()[:-1024]+b'\x89PNG')
    key,state,adapt=setup(game,key,root,cap)
    run(key,OUT=root,GAMES={key:('jh',0)},CARTS={'jh':(0xc2+int(game=='spartan'),17,17,1)},
        seed=lambda _:state,rom=lambda _:rom(game),adapt=adapt,record_trace=True,buttons=0)
    assert (root/(key+'-gameplay.bin')).read_bytes()==(PREV/'sim01'/(key+'-gameplay.bin')).read_bytes()


def replay(key,trial=TRIAL):
    if key=='capture':return capture()
    if key=='control':return capture('spartan')
    if key=='phase':return phase(trial)
    assert key in ('sai','spartan')
    gameplay(key,trial)


if __name__=='__main__':
    for key in sys.argv[1:]:
        replay(key)
        print('PASS',key,flush=True)
