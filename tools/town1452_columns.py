# SPDX-License-Identifier: MIT
"""Directed one-column scroll, using real captured rows and forced bank alternation."""
import sys,json
from town1452_arm import cpu,load,OUT,JBR,bench

def motion(n):
    (data,pattern,pixels),_=load(n)
    rows=len(data[0])//33
    assert rows in (28,29) and len(data[0])==33*rows and not data[3] and not data[7]
    yield data,pattern,pixels
    yield data,pattern,pixels
    origin=data[4][0]
    for x,y in [(0,-1)]*3+[(1,-1)]*3+[(2,-1)]*3+[(3,-1)]*3:
        parts=data[:]
        h=x+(origin&31)+((origin>>5)&32)
        v=((origin>>5)&31)+y
        parts[0]=[data[0][((row+y)%rows)*33+(col+x)%32] for row in range(rows) for col in range(33)]
        parts[4]=[(w&~2047)|(h&31)|((h&32)<<5)|((v%30)<<5) for w in data[4]]
        yield parts,pattern,None

def run(tag='column',scene='ref'):
    source='ref' if scene=='ref' else 0
    frames=list(motion(source))
    report={}
    for mode in ('release','debug'):
        for name,arm,flag,fast in [('baseline',JBR.parent/'beta',False,False),('changed',OUT.parent/tag,True,True)]:
            key=mode+'-'+name
            sources=[cpu.video.blocks(data[0],generation=g) for g,data in enumerate(frames,1)]
            # Literal per-cell map inputs are used only for this directed test.
            # Preserve the standard 7-byte raster width and rebind all records.
            from unittest.mock import patch
            import town1452_arm as worker
            def bind(packets,g,mask):
                updated=list(packets)
                h=bytearray(updated[0])
                h[10:12]=(int.from_bytes(h[10:12],'big') | (mask<<4)).to_bytes(2,'big')
                updated[0]=bytes(h)
                return updated
            with patch.object(worker,'rebind',bind):
                r=report[key]=bench(arm,mode,frames,sources,flag,fast)
            print(key,r['pixels_sha256'][:10],r['warm_map_bytes'],sum(x[2] for x in r['trace']),flush=True)
            assert r['pixels_sha256']==next(iter(report.values()))['pixels_sha256']
    (OUT/(tag+'-columns-'+scene+'.json')).write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':run(*sys.argv[1:])
