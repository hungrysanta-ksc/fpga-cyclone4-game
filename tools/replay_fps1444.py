# SPDX-License-Identifier: MIT
"""Check both output banks and inject stale ordinary scroll across a split."""
import json
from struct import unpack_from,pack_into
from unittest.mock import patch
from prepare_fps1444 import OUT,PRIOR,ARM,BASE,MODES
import replay_fps1432 as cpu
import replay_fps1443 as prev
import check_fps1443 as pattern

def sample(key):
    if key=='menu':
        with patch.object(pattern,'PRIOR',OUT):
            return prev.frame(OUT/'after','boss')
    return prev.frame(PRIOR/'after',key)

def scroll_rows(data):
    rows=[]
    pos=0
    while data[pos]:
        n,x,y=unpack_from('<BHH',data,pos)
        rows.extend([(x,(y+1)&255)]*n)
        pos+=5
    assert len(rows)==224
    return rows

original=cpu.picture

def run(key,arm,mode):
    frames=[sample(k) for k in (['item0','item1','item2'] if key=='item' else [key]*3)]
    frames.append(frames[-1])
    trial=cpu.Trial(arm,mode,cpu.layout(arm,mode))
    stats=[]
    def compare(parts,bank,scroll,oam,count):
        expected=original(parts,bank,scroll,oam,count)
        coords=scroll_rows(scroll)
        assert [y for y,w in enumerate(parts[4]) if w>>49&1]==[143]
        ui=coords[144]
        if key!='boss' or arm==ARM:assert all(x==ui for x in coords[144:])
        stale=bytearray(scroll)
        # Hold an earlier ordinary scroll at the return from the
        # independently composed line. Do not modify pixels, tiles or OAM.
        held=coords[64 if key=='menu' else 142]
        pos=y=0
        while stale[pos]:
            if y>=144:pack_into('<HH',stale,pos+1,held[0],(held[1]-1)&1023)
            y+=stale[pos]
            pos+=5
        shifted=original(parts,bank,stale,oam,count)
        wrong=sum(a!=b for a,b in zip(expected,shifted))
        delta=[(ui[0]-held[0])%512,(held[1]-ui[1])%256]
        if arm==ARM:
            assert set(coords[:143]+coords[144:])=={(0,0)} and not wrong
        if key in ('item','menu') and arm==BASE:
            assert wrong and delta==([120,0] if key=='item' else [0,24]),(key,delta,wrong)
        stats.append(dict(held=held,ui=ui,delta=delta,changed_pixels=wrong,table_bytes=pos+1))
        return expected
    with patch.object(cpu,'picture',compare):
        data=cpu.play(trial,0x7d if key=='item' else 0xc1,frames,dirty_pages=[255,0,0,0])
    assert stats[0]==stats[-1]
    print(key,arm.parent.name,mode,stats[0],data['trace'][-1],flush=True)
    return dict(scene=stats[0],sha256=data['pixels_sha256'],warm=data['trace'][-1])

def main():
    out={}
    for key in ('item','menu','boss'):
        results={}
        for label,arm in [('1443',BASE),('1444',ARM)]:
            a,b=[run(key,arm,mode) for mode in MODES]
            assert a==b
            results[label]=a
        assert results['1443']['sha256']==results['1444']['sha256']
        out[key]=results
    (OUT/'split.json').write_text(json.dumps(out,indent=2)+'\n')

if __name__=='__main__':main()
