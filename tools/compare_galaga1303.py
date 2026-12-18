# SPDX-License-Identifier: MIT
"""Fixed OAM replay. Duplicate owners, palette splits and overflow are never silently clipped."""
from stage_nes_slots1303 import ROOT,prior
from loader_cart1102 import run,TESTS
from report_galaga1302 import fragments
from itertools import groupby
from collections import defaultdict
from test_galaga1302 import rom
import json

def frames():
    lines=(prior.ROOT/'attract.trace').read_text().splitlines()
    assert len(lines)==7200
    for i,s in enumerate(lines[1::2],1):
        c,m,o=s.split()
        yield i,int(c),int(m),bytes.fromhex(o)

def collect(ctrl,mask,oam,primary):
    # NES sprite evaluation takes the first eight in-range owners, regardless
    # of transparency. Apply crop only to the displayed lines.
    rows=[[] for _ in range(224)]
    if mask&16:
        assert ctrl&32
        for i in range(64):
            y,t,a,x=oam[4*i:4*i+4]
            for dy in range(16):
                r=y+dy-7
                if not 0<=r<224 or len(rows[r])==8:continue
                off=15-dy if a&128 else dy
                tag=(t&1)*256+(t&254)+off//8
                rows[r].append((i,x,a&0xe3,tag,off&7))
    events=[]
    records=[]
    slots={}
    for y,line in enumerate(rows):
        for rank,(i,x,a,tag,fine) in enumerate(line):
            owner=i if primary else rank*8
            attr=a|((owner&7)<<2)
            events.append(((owner>>3)<<50)|(1<<49)|(attr<<41)|(x<<33)|(y<<25)|(fine<<13)|tag)
            top=y-(7-fine if a&128 else fine)
            key=((owner>>3)<<46)|(attr<<30)|(x<<22)|((top&511)<<13)|tag
            last,slot=slots.get(owner,(-1,None))
            if last!=key:
                slot=len(records)
                records.append(key)
                slots[owner]=(key,slot)
            records[slot]|=1<<(38+fine)
    return rows,events,records

def simulate():
    path=ROOT/'objects.txt'
    with path.open('w') as f:
        for i,c,m,o in frames():
            _,events,records=collect(c,m,o,True)
            print(len(events),len(records),file=f)
            f.writelines(f'{e:x}\n' for e in events+records)
    print(run('obj',ROOT/'nr0','galaga1303',(TESTS/'galaga1303.sv').read_text(),
              'nes_native_compact181',OUT=ROOT,pins=path)[-300:])

def owner(v):
    return ((v>>46)&7)*8+((v>>32)&7)

def decode(records):
    rows=[[] for _ in range(224)]
    for v in sorted(records,key=owner):
        top=(v>>13)&511
        if top>=256:top-=512
        attr=(v>>30)&255
        for f in range(8):
            if not (v>>(38+f))&1:continue
            y=top+(7-f if attr&128 else f)
            assert 0<=y<224 and len(rows[y])<8
            assert not rows[y] or rows[y][-1][0]<owner(v)
            rows[y].append((owner(v),(v>>22)&255,attr&0xe3,v&8191,f))
    return rows

# One palette and no mid-frame OAM writes. Mirror the retained OBJ keys and
# deterministic eviction order in nes_resident211_slot. Alternate displayed
# banks after a successful presentation only. This is not a VBlank scheduler.
class Resident:
    def __init__(self):
        self.tags=[]
        self.banks=[set(),set()]
        self.target=0
    def plans(self,records):
        used=set()
        keys=set()
        generated=0
        for v in sorted(records,key=owner):
            k=(v&8191,(v>>38)&255)
            if k in keys:continue
            keys.add(k)
            if k in self.tags:
                slot=self.tags.index(k)
            else:
                if len(self.tags)<128:
                    slot=len(self.tags)
                    self.tags.append(k)
                else:
                    slot=next(i for i in range(128) if i not in used)
                    self.tags[slot]=k
                for b in self.banks:b.discard(slot)
            assert slot not in used
            used.add(slot)
            if slot not in self.banks[self.target]:
                generated+=1
                self.banks[self.target].add(slot)
        self.target^=1
        return generated

def evaluate():
    stats=[]
    old,new,every=Resident(),Resident(),Resident()
    for i,c,m,o in frames():
        rows,_,updated=collect(c,m,o,True)
        before=collect(c,m,o,False)[2]
        assert len(before)==fragments(c,m,o) and len(updated)<=128
        assert rows==decode(updated),i
        pair=None if len(before)>128 else (old.plans(before),new.plans(updated))
        stats.append((len(before),len(updated),pair,every.plans(updated),sum(map(len,rows))))
    def window(data):
        common=[v[2] for v in data if v[2]!=None]
        def longest(k):
            return max((len(list(g)) for x,g in groupby(data,key=lambda v:v[k]>128) if x),default=0)
        return dict(frames=len(data),rows_checked=sum(v[4] for v in data),
                    rejected=[sum(v[k]>128 for v in data) for k in (0,1)],
                    peak=[max(v[k] for v in data) for k in (0,1)],
                    longest_rejected=[longest(k) for k in (0,1)],
                    common=len(common),common_obj_plans=[sum(v[k] for v in common) for k in (0,1)],
                    all_new_obj_plans=sum(v[3] for v in data))
    result=dict(all=window(stats),nominal_20_30=window(stats[1200:1800]),
                bins=[window(stats[i:i+300]) for i in range(0,3600,300)])
    assert result['all']['rejected']==[1012,0]
    print(result['all'],result['nominal_20_30'])
    (ROOT/'model.json').write_text(json.dumps(result,indent=2))
    return result

if __name__=='__main__':evaluate()
