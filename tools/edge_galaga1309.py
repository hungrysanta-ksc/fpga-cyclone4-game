# SPDX-License-Identifier: MIT
"""Vertical NROM scroll mapped from the no-input recording, not from a static frame."""
from galaga1306 import baseline,fields,old,frames,np,collect,Image,io,ref,rom,Rotating
from stage_nes_slots1309 import ROOT,link
from stage_nes_slots1307 import link as oldlink
from wire_galaga1306 import layout,change,Trial,blocks
import sys,json

def scenes():
    if not (ROOT/'edge.trace').exists():
        ref.run_script('edge',rom('galaga'),'galaga1309',ROOT,disable_db=True)
    parts=fields('galaga',OUT=old,edition=1303)
    base=list(frames())
    x=(np.arange(33)-1)%32
    with (ROOT/'edge.trace').open('rb') as f:
        for k in [*range(1,311),*range(3271,3601)]:
            j,c,m,t,n=map(int,f.readline().split())
            nt=np.frombuffer(f.read(2048),np.uint8).reshape(2,1024)
            o=f.read(256)
            assert base[k-1]==(j,c,m,o)
            p=np.frombuffer(f.read(32),np.uint8)
            im=np.asarray(Image.open(io.BytesIO(f.read(n))).convert('RGB')).astype(int)
            if m!=30 or k in (5,8,3429):continue
            assert (t&31)==31 and c in (176,178)
            # Row 8 is the first captured scanline. This cart has horizontal mirroring.
            origin=1+((t>>5)&31)
            fine=t>>12
            y=origin+np.arange(28+bool(fine))[:,None]
            row=y%30
            page=(((t>>11)&1)+y//30)%2
            attr=(nt[page,960+(row//4)*8+x//4]>>((row&2)*2+(x&2)))&3
            parts[0]=(nt[page,32*row+x].astype(int)+256+(attr<<14)).ravel().tolist()
            parts[1]=list(range(fine,224+fine))
            parts[2]=collect(c,m,o,True)[2]
            parts[5]=p.tolist()
            # Carry coarse and fine Y separately from the compact group ID.
            parts[4]=[(v&~0x7be0)|(((origin+(r>>3))%30)<<5)|((r&7)<<12)|
                      ((((t>>11)&1)^((origin+(r>>3))//30))<<11)
                      for v,r in zip(parts[4],parts[1])]
            yield k,parts.copy(),im[8:232] @ [65536,256,1]
        assert not f.read()

def replay(trial):
    data=list(scenes())
    offsets=layout()
    assert len(data)==629
    report={}
    for name,window in [('first',[v for v in data if v[0]<=300]),
                        ('last',[v for v in data if v[0]>=3301])]:
        for phase in (0,1):
            frames=[v for v in window if v[0]%2==phase]
            stats={}
            for key,target,mode in [('prior',oldlink(1308),'debug'),('debug',link(trial),'debug'),('release',link(trial),'release')]:
                # Seed from cold on each pass. Every received map is reconstructed
                # separately for the two banks and compared to the linked planner.
                events=change(target,mode,frames,offsets)
                stats[key]=dict(frames=len(events),pixels=57344*len(events),
                     **{f:sum(a[f] for a in events) for f in ('packets','wire','payload')},
                     first_pair=[e['wire'] for e in events[:2]],
                     peak_warm=max(e['wire'] for e in events[2:]))
                print(name,phase,key,stats[key],flush=True)
            assert stats['debug']==stats['release']
            assert all(stats['debug'][q]<stats['prior'][q] for q in ('packets','wire','payload'))
            report[name+str(phase)]=stats
    (ROOT/trial/'edge.json').write_text(json.dumps(report,indent=2))

if __name__=='__main__':replay(sys.argv[1])
