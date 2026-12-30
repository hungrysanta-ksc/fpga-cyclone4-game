# SPDX-License-Identifier: MIT
"""Check a vertical crossing and the original horizontal sample on a linked ARM build.

Create slots with town1453.py, run town1453_rtl.ps1 via the project FLOAT
wrapper and then this script with a profile (base or candidate) and axis
(left or up). The 1452 horizontal captures are reused without modification.
Five vertical frames have two overlapping windows of four comparable frames.
Traffic models a delayed peer, not elapsed physical time or FPS.
"""
from collections import defaultdict,Counter
from hashlib import sha256
from unittest.mock import patch
from PIL import Image
from town1453 import OUT, OLD, START, LENGTH
import town1452_arm as worker
import sys,json

class Meter(worker.Bench):
    unmetered=False
    def call(self,name,args):
        result=super().call(name,args)
        self.meter=getattr(self,'meter',0)+self.insns
        return result
    def play_frame(self,g):
        self.meter=0
        result=super().play_frame(g)
        self.sample.append(self.meter)
        return result

def read_axis(axis):
    assert axis in ('up','left')
    root=OUT if axis=='up' else OLD
    n=LENGTH if axis=='up' else 4
    first=START+1 if axis=='up' else 147
    with patch.object(worker,'OUT',root):
        data=[worker.load(i) for i in range(n)]
    log=(root/'rtl/sim/jbk-vsim.log').read_text(errors='replace')
    assert 'CHRWRITE' not in log and 'PASS pin capture' in log
    proof=[]
    for i,((p,_,pix),blocks) in enumerate(data):
        with Image.open(root/f'ref/jbk{first+i}/jbk.png') as image:
            rgb=image.convert('RGB').crop((0,8,256,232)).tobytes()
        classes=defaultdict(Counter)
        for j,c in enumerate(pix):
            classes[c][rgb[3*j:3*j+3]]+=1
        conv={c:h.most_common(1)[0][0] for c,h in classes.items()}
        diff=sum(conv[c]!=rgb[3*j:3*j+3] for j,c in enumerate(pix))
        nonsequential=[y for y in range(1,224) if p[1][y]!=p[1][y-1]+1]
        proof.append(dict(frame=first+i,pixels=len(pix),colors=len(classes),mesen_colors=len(set(conv.values())),
                          differences=diff,sha=sha256(pix).hexdigest(),fine_x=(p[4][0]>>30)&7,
                          coarse_y=(p[4][0]>>5)&31,fine_y=p[1][0]&7,folds=nonsequential,
                          rows=len(p[0])//33,objects=len(p[2]),exceptions=len(p[3]),blocks=len(blocks)))
        print('PPU',proof[-1],flush=True)
    (OUT/(axis+'-source.json')).write_text(json.dumps(proof,indent=2)+'\n')
    assert all(not d['differences'] and d['colors']==d['mesen_colors'] for d in proof)
    return data

def play(arm,mode,data):
    frames,sources=zip(*data)
    with patch.object(worker,'Bench',Meter),patch.object(Meter,'sample',[],create=True):
        r=worker.bench(arm,mode,frames,sources,True,True)
        r['arm_instructions']=Meter.sample
    return r

def run(tag='base',axis='up'):
    target=OLD.parent/'column' if tag=='base' else OUT.parent/tag
    data=read_axis(axis)
    report={}
    for mode in ('release','debug'):
        for start in range(len(data)-3):
            key=f'{mode}-{start}'
            r=report[key]=play(target,mode,data[start:start+4])
            print(tag,axis,key,r['trace'][2:],r['traffic'][2:],r['arm_instructions'][2:],flush=True)
            if mode=='debug':
                other=report['release-'+str(start)]
                assert r['pixels_sha256']==other['pixels_sha256']
            if tag!='base':
                baseline=json.loads((OUT/('base-'+axis+'.json')).read_text())[key]
                assert r['pixels_sha256']==baseline['pixels_sha256']
    (OUT/(tag+'-'+axis+'.json')).write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':run(*sys.argv[1:])
