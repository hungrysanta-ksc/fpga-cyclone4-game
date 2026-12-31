# SPDX-License-Identifier: MIT
"""Restore the user's FME-7 Batman checkpoint and record primary sprite memory."""
from pathlib import Path
from unittest.mock import patch
from collections import Counter
from itertools import groupby
import json,struct,sys
from nes_library1458 import save,rom
import probe_surom1085 as ref

REPO=Path(__file__).resolve().parents[1]
OUT=REPO.parent/'probes/nes-window1473/bat'
CRC=0x15f9a645
HITS={'right':[61,146,212,278,344,423,491],'still':[127]}

def capture(action='right'):
    root=OUT if action=='right' else OUT/action
    data=save(CRC,1,4).read_bytes()[36:]
    assert len(data)==21264 and not data[40]&8
    src=(REPO/'tests/nes-functional/vrc6_slot1079.lua').read_text()
    src=src.replace('local src=assert(io.open(@SLOT@,"rb")):read("*a")','local src=(@SLOT@):gsub("..",function(pair)return string.char(tonumber(pair,16))end)')
    src=src.replace('@TRACE@,"w"','@OUT@,"wb"')
    src=src[:src.index(' emu.write(0x8000,')]+"""
 local function setreg(a,v)
  emu.write(0x8000,a,m.nesMemory)
  emu.write(0xa000,v,m.nesMemory)
 end
 for i=0,7 do setreg(i,bits(33,8*i,255)) end
 setreg(8,bits(34,12,255))
 for i=0,2 do setreg(9+i,bits(34,i*4,15)) end
 setreg(12,bits(34,24,3))
 setreg(14,bits(34,26,255));setreg(15,bits(34,34,255))
 setreg(13,bits(34,42,1)*128+bits(34,43,1))
 emu.write(0x8000,bits(34,20,15),m.nesMemory)
 if emu.getMemorySize(m.nesWorkRam)==8192 then
  for i=0,8191 do emu.write(i,src:byte(13073+i),m.nesWorkRam) end
 end
 emu.write(0x2000,0x80+bits(5,2,1)*16+bits(5,1,1)*8+bits(5,3,1)*32,m.nesMemory)
 emu.write(0x2001,bits(5,5,255),m.nesMemory)
 emu.write(0x4017,bits(20,19,3)*64,m.nesMemory)
"""+src[src.index(' local s=emu.getState()'):]
    controls={'right':'field>=4','still':'false'}
    src=src.replace('up=@UP@ and field>=2','right='+controls[action])
    src=src.split(' local p=emu.getScreenBuffer()')[0]+r'''
 local b={}
 for i=0,255 do b[#b+1]=string.char(emu.read(i,m.nesSpriteRam)) end
 local im=""
 if field%10==0 or field<100 then im=emu.takeScreenshot() end
 log:write(table.concat(b),string.pack('<I4',#im),im)
 field=field+1
 if field==810 then log:close();emu.stop(0) end
end,emu.eventType.endFrame)
'''
    f=root/'tests/nes-functional/bat.lua'
    f.parent.mkdir(parents=True,exist_ok=True)
    f.write_text(src)
    with patch.object(ref,'ROOT',root):
        raw=ref.run_script('bat',rom(CRC),'bat',root,SLOT=json.dumps(data.hex()),disable_db=True)
    pos=0;frames=[]
    for i in range(810):
        frames.append(raw[pos:pos+256])
        size,=struct.unpack_from('<I',raw,pos+256)
        pos+=260
        if size:(root/f'{i}.png').write_bytes(raw[pos:pos+size])
        pos+=size
    assert pos==len(raw)
    (root/'oam.bin').write_bytes(b''.join(frames))

def sample(root):
    # End-frame OAM is used on the next visible screen. Both the orange
    # and blue sprites preceding the actual disappearance are visible.
    raw=(root/'oam.bin').read_bytes()
    assert len(raw)==810*256
    counts=[]; visible=[]
    for i in range(0,len(raw),256):
        sprites=[(y,t) for y,t,_,_ in struct.iter_unpack('4B',raw[i:i+256]) if y<231]
        visible.append(any(y>=60 and t<128 for y,t in sprites))
        counts.append(sum(min(8,sum(y<row<=y+8 for y,t in sprites)) for row in range(8,232,16)))
    return counts,visible


def schedule(counts,visible,starts,stride,offset,limit):
    # Model constant source-field holds. The collector sees the signature
    # of the two preceding complete fields at each admission opportunity.
    ready=offset
    last=-1
    streak=0
    marked=[]; skips=[]
    for f in range(len(counts)):
        delta=(counts[f-1]-counts[f-2])%16 if f>=2 else 0
        changed=limit is not None and limit<=delta<=16-limit
        if not changed:streak=0
        if f<ready:continue
        switch=(f-last)%2
        if not switch and streak==3:
            skips.append(f)
            continue
        streak=streak+1 if changed and not switch else 0
        last=f
        ready=f+stride
        marked.append(f)
    hits=[[visible[f] for f in marked if a<=f<a+32] for a in starts]
    longest=max((len(list(g)) for hit in hits for seen,g in groupby(hit) if not seen),default=0)
    if limit is not None:
        assert all(0<sum(hit)<len(hit) for hit in hits)
        assert all(any(a<=f<=a+32 for a in starts) for f in skips)
        if stride%2:assert not skips
    return dict(stride=stride,offset=offset,threshold=limit,accepted=len(marked),skips=skips,
                shown=list(map(sum,hits)),total=list(map(len,hits)),longest_hidden=longest)


def report(action):
    root=OUT if action=='right' else OUT/action
    counts,visible=sample(root)
    starts=HITS[action]
    for a in starts:
        assert all(visible[a-33:a]) and visible[a:a+32]==[False,True]*16
    distances=[Counter(abs(counts[f]-counts[f-1]) for f in range(a,a+32)) for a in starts]
    trials=[schedule(counts,visible,starts,s,o,k) for k in (None,4,3,2) for s in range(1,5) for o in range(s)]
    (root/'model.json').write_text(json.dumps(dict(starts=starts,abs_delta=distances,schedules=trials),indent=2))
    for r in trials:
        if r['stride']==2:
            print(action,r['threshold'],r['offset'],r['shown'],r['longest_hidden'],len(r['skips']))


if __name__=='__main__':
    for action in sys.argv[1:] or list(HITS):
        if action=='report':
            for scene in HITS:report(scene)
        else:
            capture(action)
            report(action)
