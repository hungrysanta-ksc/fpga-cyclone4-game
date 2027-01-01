# SPDX-License-Identifier: MIT
"""Matched FPGA captures, independently verified full-frame renders and packet counts."""
from check_fps1476 import q,fold,run,patch,sample as prior_sample,OUT as BASE
import sys,json
OUT=BASE.parent/'nes-window1477'


def sample(key):
    if key not in ('pan46','pan52'):return prior_sample(key)
    # Move the physical origin of selected upper bands to
    # the other nametable, keeping all sampled pixels, CHR and OBJ.
    p,pattern,rgb=prior_sample('next')[0][0]
    moved=list(p)
    moved[4]=[v^(1<<10) if y<(176 if key=='pan46' else 193) and not (v>>49&1) else v for y,v in enumerate(p[4])]
    a=(p,pattern,rgb)
    b=(moved,pattern,rgb)
    return [a,a,b,b,a,a],list(range(6))


def check(key,trial,mode):
    if key=='mix':
        frames=sum([sample(k)[0] for k in ('jump50','attack','jump18','idle803')],[])*2
        valid=list(range(len(frames)))
    else:
        frames,valid=sample(key)
    root=BASE/'release1476' if trial=='base' else OUT/trial
    with patch.object(q.b,'fold',fold):
        data,tx,cost=run(root,mode,frames,162)
    data.update(wire=[sum(map(len,row)) for row in tx],thumb=cost,indices=valid,
                maps=[sum(int.from_bytes(p[15:17] if p[1]!=2 else p[13:15],'little') for p in row if p[0]==225 and p[2]==2 and p[1] in (2,4,5)) for row in tx],
                seal=[int.from_bytes(next(p for p in row if p[:2]==bytes([225,3]))[27:29],'little') for row in tx],
                obj=[t['obj_tiles'] for t in data['tiles']],
                bulk=[sum(p[:3]==bytes([225,7,1]) for p in row) for row in tx])
    path=OUT/(trial+'-'+key+'-'+mode+'.json')
    if trial!='base':
        ref=json.loads((OUT/('base-'+key+'-release.json')).read_bytes())
        assert data['pixels_sha256']==ref['pixels_sha256']
        if mode=='debug':
            other=json.loads((OUT/(trial+'-'+key+'-release.json')).read_bytes())
            assert dict(data,thumb=0)==dict(other,thumb=0)
    path.write_text(json.dumps(data,indent=2))
    print(key,trial,mode,valid,sum(data['wire']),data['warm_map_bytes'],sum(data['obj']),sum(data['bulk']),cost,flush=True)


if __name__=='__main__':
    for key in sys.argv[3:]:
        for trial in sys.argv[1].split(','):
            check(key,trial,sys.argv[2])
