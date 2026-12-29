# SPDX-License-Identifier: MIT
"""Exercise alternating map banks on Mesen-derived talk, typing and movement samples."""
from unittest.mock import patch
import json,sys
from village1454 import BASE, OUT, Stress, wire, layout
import path1454_fields as path
from town1453_fold import literal


def scene():
    frames=[]
    nums=[]
    for name,(start,size,_) in path.CASES.items():
        for n in range(start+1,start+size+1):
            frames.append(path.rebuild(path.OUT,n))
            nums.append(n)
    return frames,nums


def exercise(root,mode):
    portion,nums=scene()
    frames=portion*3
    sources=[wire.cpu.video.blocks(f[0],generation=i+1) for i,f in enumerate(frames)]
    masks=[0]
    for i in range(1,len(frames)):
        a,b=frames[i-1][1],frames[i][1]
        clean=255
        for j in range(0,len(a),1024):
            if a[j:j+1024]!=b[j:j+1024]:clean&=~(1<<((j//1024)&7))
        masks.append(clean)
    runner=Stress(root,mode,layout(root,mode))
    def bind(data,g,mask):
        return literal(data,g,masks[g-1] if mask else 0)
    view=wire.cpu.picture
    seen=[]
    def observe(*args):
        pix=view(*args)
        seen.append(pix)
        return pix
    with patch.object(wire,'rebind',bind),patch.object(wire.cpu,'picture',observe),patch.object(wire,'Bench',return_value=runner):
        report=wire.bench(root,mode,frames,sources,True,True)
    length=len(portion)
    assert len(seen)==3*length
    assert seen[:length]==seen[length:2*length]==seen[2*length:]
    q=runner.peer
    assert q.sent==q.retired
    return dict(frames=len(frames),inputs=nums,sha=report['pixels_sha256'],balanced_calls=runner.balance,
                peak_stack=max(runner.depth),peak_outstanding=q.max_used,peak_e0=max(runner.windows),
                per_cycle_stack=[max(runner.depth[i:i+length]) for i in range(0,len(frames),length)],
                traffic=q.sent,retired=q.retired)


if __name__=='__main__':
    variant=sys.argv[1]
    root=BASE if variant=='base' else OUT.parent/variant
    stats={}
    for mode in (('debug',) if sys.argv[1]=='long' else ('release','debug')):
        r=stats[mode]=exercise(root,mode)
        print(variant,mode,r,flush=True)
        assert r['sha']==stats.get('release',r)['sha']
    (OUT/(variant+'-dialogue.json')).write_text(json.dumps(stats,indent=2)+'\n')
