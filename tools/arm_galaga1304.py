# SPDX-License-Identifier: MIT
"""Match both firmware links to the captured attract mode. No M4 timing estimate."""
import json,sys
import arm_galaga1303 as baseline
from arm_galaga1303 import np,fields,ROOT,raster,collect
from stage_nes_slots1304 import link,root
from compare_galaga1303 import Resident,owner,frames
from test_galaga1302 import rom
from zlib import crc32

class Rotating(Resident):
    serial=0
    def plans(self,records):
        self.serial+=1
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
                    slot=(2*self.serial)&127
                    while slot in used:slot=(slot+1)&127
                    self.tags[slot]=k
                for b in self.banks:b.discard(slot)
            assert slot not in used
            used.add(slot)
            if slot not in self.banks[self.target]:
                generated+=1
                self.banks[self.target].add(slot)
        self.target^=1
        return generated

def pictures():
    assert crc32(rom('galaga').read_bytes())==0x0602f982
    parts=fields('galaga',OUT=ROOT,edition=1303)
    y,x=np.indices((28,33))
    x=(x-1)%32
    for i,c,m,o,nt,p,ref in raster():
        attr=(nt[0,960+(y//4)*8+x//4]>>((y&2)*2+(x&2)))&3
        parts[0]=(nt[0,32*y+x].astype(int)+256+(attr<<14)).ravel().tolist()
        parts[5]=p.tolist()
        parts[2]=collect(c,m,o,True)[2]
        yield i,parts.copy(),ref

def boot_model():
    caches=[Resident(),Rotating()]
    rows=[[c.plans(t) for c in caches] for i,ctrl,mask,obj in frames()
          for t in [collect(ctrl,mask,obj,True)[2]]]
    assert len(rows)==3600
    return {s:list(map(sum,zip(*data))) for s,data in [('all',rows),('20_25',rows[1200:1500]),('25_30',rows[1500:1800])]}

def main():
    out=root(1304)
    runs={'1303':baseline.Run(baseline.LINK,'debug')}
    for edition in (1304,1305):
        for mode in ('debug','release'):
            r=baseline.Run(link(edition),mode)
            r.model=Rotating()
            runs[str(edition)+mode]=r
    for i,parts,ref in pictures():
        for r in runs.values():r.step(i,parts,ref)
        assert len({r.counts[-1] for r in list(runs.values())[1:]})==1
        if i%100==0:print(i,flush=True)
    assert i==1800 and sum(runs['1303'].counts)==1496
    report=dict(from_boot_model=boot_model(),cold_20_30={})
    for key,r in runs.items():
        report['cold_20_30'][key]=dict(pixels_equal=len(r.counts)*57344,requests=sum(r.counts),
            first_300=sum(r.counts[:300]),last_300=sum(r.counts[300:]),peak=max(r.counts))
    print(report)
    (out/'linked.json').write_text(json.dumps(report,indent=2))

if __name__=='__main__':main()
