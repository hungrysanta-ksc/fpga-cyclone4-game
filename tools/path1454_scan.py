# SPDX-License-Identifier: MIT
"""Detect visible-line EXRAM splits. Compare restored nametables with independent NMI saves."""
import json
from collections import defaultdict,Counter
from path1454 import OUT,seed
from path1454_scene import CASES


def scan():
    data=seed.slot()
    nt=bytearray(data[263944:265992])
    ex=bytearray(data[776:1800])
    events=defaultdict(list)
    for line in (OUT/'events.txt').read_text().splitlines():
        if line.startswith('END'):continue
        n,y,d,a,v=line.split()
        a=int(a,16)
        if a in (0x2005,0x2000) or 0x5c00<=a<=0x5fff or 0x12000<=a<0x13f00:
            events[int(n)].append((int(y),int(d),a,int(v,16)))
    targets={n for start,size,_ in CASES.values() for n in range(start,start+size+1)}
    counts=Counter()
    active=[]
    exact=0
    table=[]
    repeats=0
    for f in range(3600):
        scroll=[]
        exwrites=defaultdict(list)
        visible=False
        addr=False
        for y,d,a,v in events[f]:
            if a==0x2000:ctrl=v
            if a==0x2005:
                if y<240:visible=True
                else:scroll.append(v)
            if a>=0x12000:
                nt[a&2047]=v
                if y<240:addr=True
            if 0x5c00<=a<=0x5fff:
                if y<240:
                    exwrites[a&1023].append((y,d,ex[a&1023]))
                ex[a&1023]=v
        if f+1 in targets:
            snap=(OUT/f'ref/jbk{f+1}/checkpoint.bin').read_bytes()
            assert ex==snap[776:1800],f
            assert nt==snap[263944:265992],(f,sum(x!=y for x,y in zip(nt,snap[263944:265992])))
            exact+=1
        if visible:
            registers=[(a,v) for y,d,a,v in events[f] if a in (0x2000,0x2005)]
            assert len(registers)==6 and registers[:3]==registers[3:]
            repeats+=1
        if len(scroll)<2 or addr:continue
        hx,vy=scroll[-2:]
        left=(hx>>3)|((ctrl&1)<<5)
        last=None
        groups=0
        delayed=0
        splits=[]
        for row in range(224):
            cy=((vy+row+8)>>3)%30
            if row and (vy+row)&7 and not exwrites:continue
            cells=[]
            for x in range(33):
                col=(left+x)&63
                at=cy*32+(col&31)
                attr=ex[at]
                if at in exwrites:
                    sample=(row+8,1+(x-2)*8) if x>=2 else (row+7,321+x*8)
                    for y,d,prev in exwrites[at]:
                        if sample<(y,d):
                            if attr!=prev:delayed+=1
                            attr=prev
                            break
                cells.append((attr<<8)|nt[at+(col//32)*1024])
            if cells!=last:
                groups+=1
                if row and (vy+row)&7:splits.append(row)
            last=cells
        counts[groups]+=1
        if delayed:
            active.append((f,groups,delayed,splits))
        if groups>=32:table.append(f)
    print('nmi matches',exact,'groups',counts,'delayed',len(active),active[:12], 'at 32+',table[:25])
    facts=dict(nmi_matches=exact,stable_scroll_frames=sum(counts.values()),repeated_scroll_writes=repeats,groups=dict(counts),delayed=active,full=table)
    (OUT/'scan.json').write_text(json.dumps(facts,indent=2))

if __name__=='__main__':scan()
