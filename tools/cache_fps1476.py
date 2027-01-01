# SPDX-License-Identifier: MIT
"""Compare 128-slot policies on Mesen end-of-frame primary OAM estimates.
Excludes mid-frame banking, raster overrides and ARM-only raw-line exclusions.
"""
from board_fps1475 import OUT as BASE
import json
OUT=BASE.parent/'nes-window1476'


def keys(row):
    ctrl,*banks=row[14:23]
    entries=row[23:]
    assert len(entries)==256
    visible=[0]*224
    tiles={}
    for i in range(0,256,4):
        y,t,attr,x=entries[i:i+4]
        tall=bool(ctrl&32)
        start=(t&254)+256*(t&1) if tall else t+32*(ctrl&8)
        for k in range(16 if tall else 8):
            line=y-7+k
            if not 0<=line<224 or visible[line]>=8:continue
            visible[line]+=1
            f=k if not attr&128 else (15 if tall else 7)-k
            a=start+(f>>3)
            tag=64*banks[a>>6]+(a&63)
            key=i,tag
            tiles[key]=tiles.get(key,0)|(1<<(f&7))
    return list(dict.fromkeys((t,m) for (_,t),m in tiles.items()))


def plan(seq,stride,policy):
    slots=[];state={};cursor=0
    writes=pieces=0
    for frame,work in enumerate(seq,1):
        used=set()
        current=[]
        def hint(pair):
            tag,mask=pair
            if policy=='low':return tag&255
            if policy=='tag':return tag
            if policy=='wide':return (tag&127,mask)
            return pair
        soon={hint(k) for k in work}
        for k in work:
            if k not in state:
                if len(slots)<128:
                    pos=len(slots)
                    slots.append(k)
                else:
                    start=frame*stride if stride else cursor
                    pos=None
                    for i in range(128):
                        j=(i+start)&127
                        if j in used:continue
                        if pos is None:pos=j
                        if hint(slots[j]) not in soon:
                            pos=j
                            break
                    del state[slots[pos]]
                    slots[pos]=k
                    cursor=pos+1
                state[k]=[pos,0]
            pos,res=state[k]
            used.add(pos)
            if not res&(1<<(frame&1)):
                state[k][1]|=1<<(frame&1)
                current.append(pos)
        writes+=len(current)
        current=set(current)
        pieces+=sum(x-1 not in current for x in current)
    return [writes,pieces]


if __name__=='__main__':
    report={}
    for name in ('attackProbe','nextattackProbe'):
        rows=[list(map(int,x.split())) for x in (OUT/name/'resume.trace').read_text().splitlines()]
        trial=report[name]={}
        seq=[keys(r) for r in rows[2:603]]
        for step in (2,3,4):
            for phase in range(step):
                sample=seq[phase::step]
                trial[f'{step}.{phase}']={f'{s}-{p}':plan(sample,s,p) for s in (4,0,16,32) for p in ('low','tag','wide','exact')}
        print(name,{k:[sum(t[k][i] for t in trial.values()) for i in range(2)] for k in next(iter(trial.values()))},flush=True)
    (OUT/'policies.json').write_text(json.dumps(report,indent=2))
