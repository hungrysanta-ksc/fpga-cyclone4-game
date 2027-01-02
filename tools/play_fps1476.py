# SPDX-License-Identifier: MIT
"""Mesen VRC4d: compare each visible frame to its two predecessors in NES time."""
from play_fps1474 import buttons,ref,CRC
from nes_library1458 import save,rom
from board_fps1475 import OUT as BASE
from pathlib import Path
from unittest.mock import patch
import json,sys
OUT=BASE.parent/'nes-window1476'
HZ=1789773


def capture(slot,name,seconds):
    root=OUT/name
    run=ref.ref.run_script
    class Done(Exception):pass
    def resume(*args,**kw):
        path=root/'tests/nes-functional/resume.lua'
        s=path.read_text()
        s=s[:s.index('local function ppuwrite')]+s[s.index('emu.addMemoryCallback(function()\n if not initialized'):]
        s=s[:s.index('local function dump')].replace('local pc=bits(1,0,65535)-2',f'local pc=bits(1,0,65535)-{2 if slot==3 else 1}')
        old='emu.addEventCallback(function() emu.setInput({right=frame>=210 and false},0) end,emu.eventType.inputPolled)'
        assert old in s
        pads=[buttons(i) if 'attack' in name else 0 for i in range(250+seconds*61)]
        if name.startswith('right'):
            pads=[(v&3)|128 if i>=210 else 0 for i,v in enumerate(pads)]
        s=s.replace(old,'local pads={'+','.join(map(str,pads))+'''}
emu.addEventCallback(function()
 local v=pads[frame+1] or 0
 emu.setInput({a=v&1~=0,b=v&2~=0,left=v&64~=0,right=v&128~=0},0)
end,emu.eventType.inputPolled)''')
        script=Path('tests/nes-functional/cadence1419.lua').read_text()
        s+='local f=out\nlocal last,older=nil,nil\nlocal n,writes,reads,polls=0,0,0,0\n'
        s+=script[script.index('emu.addMemoryCallback(function(a,v)'):].replace(' local s=emu.getState()',""" frame=frame+1
 if frame<208 then return end
 if not initialized then out:close();emu.stop(1);return end
 local s=emu.getState()""").replace('n>=3620','n>='+str(seconds*61+3))
        # End-of-frame CHR registers can already point to all-blank patterns.
        # Sample the mapping on the first scroll/mapper write after line 64.
        if 'Probe' in name:
            s=s.replace("local f=out", """local mid=nil
local function sample(a)
 if frame<207 or mid then return end
 local state=emu.getState()
 if state['ppu.scanline']>=64 and state['ppu.scanline']<222 then mid=state end
end
emu.addMemoryCallback(sample,emu.callbackType.write,0x2000,0x2007)
emu.addMemoryCallback(sample,emu.callbackType.write,0x8000,0xffff)
local f=out""")
            s=s.replace("f:write(table.concat({n,", """local meta={ctrl}
 local map=mid or s
 mid=nil
 for i=0,7 do meta[#meta+1]=(map['mapper.loCHRRegs'..i]|(map['mapper.hiCHRRegs'..i]<<4))&255 end
 for i=0,255 do meta[#meta+1]=emu.read(i,m.nesSpriteRam) end
 f:write(table.concat({n,""").replace('reads,polls},','reads,polls,table.unpack(meta)},')
        else:
            s=s.replace("local f=out", """local prevOam={}
local f=out""").replace("f:write(table.concat({n,", """local moves=0
 for i=0,255,4 do
  local y=emu.read(i,m.nesSpriteRam)
  local xy=y<232 and y*256+emu.read(i+3,m.nesSpriteRam) or -1
  if prevOam[i]~=xy then moves=moves+1 end
  prevOam[i]=xy
 end
 f:write(table.concat({n,""").replace('reads,polls},','reads,polls,moves},')
        path.write_text(s)
        raw=run(*args,**kw)
        if not raw.startswith(b'0 '):raise ValueError(raw[:128])
        raise Done
    with patch.multiple(ref,slot=lambda:save(CRC,slot,1).read_bytes()[36:],rom=lambda _:rom(CRC)),patch.object(ref.ref,'run_script',resume):
        try:ref.capture(root,'false',210+seconds*61)
        except Done:pass
    rows=[list(map(int,line.split())) for line in (root/'resume.trace').read_text().splitlines()]
    assert len(rows)==seconds*61+3
    assert all(x[0]==i and x[3:5]==[240,0] and (not i or x[2]-rows[i-1][2] in (29780,29781)) for i,x in enumerate(rows))
    result=[]
    for start,end in [(0,seconds)]+[(s,s+5) for s in range(0,seconds,5)]:
        r=[x for x in rows if start*HZ<=x[2]-rows[2][2]<end*HZ]
        result.append(dict(start=start,end=end,frames=len(r),changed=sum(x[6]>0 for x in r),
            changed2=sum(x[7]>0 for x in r),over256=sum(x[6]>256 for x in r),
            mean_diff=round(sum(x[6] for x in r)/len(r)),reads=sum(x[12]>0 for x in r)))
        if 'Probe' not in name:
            result[-1]['oam_xy']=sum(x[14]>0 for x in r)
    print(slot,name,result,flush=True)
    (OUT/(name+'.json')).write_text(json.dumps(result,indent=2))


if __name__=='__main__':
    for a in sys.argv[1:]:
        k,name,d=a.split('-')
        capture(int(k),name,int(d))
