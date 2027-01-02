# SPDX-License-Identifier: MIT
"""Matched FPGA captures, independently verified full-frame renders and packet counts."""
from check_fps1473 import q,fold,run,patch
from rtl_fps1476 import OUT,BASE
import json,sys
from functools import lru_cache


@lru_cache(maxsize=2)
def sample(key):
    if key.startswith('stride'):
        _,step,phase=key.split('-')
        frames,valid=sample('boat')
        take=slice(int(phase),None,int(step))
        return frames[take],valid[take]
    src=OUT if key in ('boat','next') else BASE
    root=src/key
    rows=json.loads((root/'compare.json').read_bytes())
    with patch.multiple(q,OUT=root,N=len(rows)):
        frames=q.poses()
    valid=[i for i,row in enumerate(rows) if row.get('new',row)['valid']=='1']
    assert valid
    return [frames[i] for i in valid],valid


def check(key,trial,mode):
    if key=='mix':
        frames=sum([sample(k)[0] for k in ('jump50','attack','jump18','idle803')],[])*2
        valid=list(range(len(frames)))
    else:
        frames,valid=sample(key)
    root=BASE/'final' if trial=='base' else OUT/trial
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
