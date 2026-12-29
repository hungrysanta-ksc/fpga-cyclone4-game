# SPDX-License-Identifier: MIT
"""Synthetic folded rows crossing coarse Y 0/29 on the same town map cells."""
from unittest.mock import patch
from town1453_arm import worker, OUT, OLD, play
import sys,json


def rows(position, packed, data, pattern):
    groups=[]
    lines=[]
    raster=[]
    for y in range(224):
        tile, fine=divmod(y+position,8)
        index=(tile%30)//2
        row=data[0][index*33:index*33+33]
        if not groups or (not fine and (not packed or groups[-1]!=row)):
            groups.append(row)
        lines.append((len(groups)-1)*8+fine)
        raster.append((data[4][y]&~0x73e0) | ((tile%30)<<5) | (fine<<12))
    copy=list(data)
    copy[0]=sum(groups,[])
    copy[1]=lines
    copy[4]=raster
    return copy,pattern,None


def literal(packets,g,mask):
    updated=list(packets)
    h=bytearray(updated[0])
    h[10:12]=(int.from_bytes(h[10:12],'big') | (mask<<4)).to_bytes(2,'big')
    updated[0]=bytes(h)
    return updated


def run(tag='base'):
    arm=OLD.parent/'column' if tag=='base' else OUT.parent/tag
    (data,pattern,pix),_=worker.load(0)
    assert not data[3] and not data[7]
    report={}
    for packed in (False,True):
        poses=[2,1,0,-1,-2,-3,-6,-7,-8,-9,-10,-11]
        frames=[rows(x,packed,data,pattern) for x in poses]
        sources=[worker.cpu.video.blocks(d[0],generation=i+1) for i,d in enumerate(frames)]
        with patch.object(worker,'rebind',literal):
            # Literal inputs for this directed test use the same 2234 event layout.
            result=play(arm,'release',list(zip(frames,sources)))
        print(tag,packed,result['pixels_sha256'][:12],result['warm_map_bytes'],[x[0] for x in result['trace'][2:]],flush=True)
        report['folded' if packed else 'plain']=result
    assert report['folded']['pixels_sha256']==report['plain']['pixels_sha256']
    if tag!='base':
        prior=json.loads((OUT/'base-folded.json').read_text())
        assert report['folded']['pixels_sha256']==prior['plain']['pixels_sha256']
    (OUT/(tag+'-folded.json')).write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':run(*sys.argv[1:])
