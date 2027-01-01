# SPDX-License-Identifier: MIT
"""Use identical pinned trace pairs for both linked ARM editions."""
from check_fps1479 import q,fold,run,patch,frames_for,cases,sample
from rtl_fps1480 import original
from board_fps1480 import BASE,OUT
from pathlib import Path
import json,sys,hashlib,shutil

def frames(key,new=True):
    if key=='injected':
        root=OUT/'inject1480-pressure'
        shutil.copyfile(original('pressure')/'idle0-pins.txt',root/'idle0-pins.txt')
        with patch.multiple(q,OUT=root,N=1):
            return q.poses()
    if key in cases:return frames_for(key,'shared')
    if not new:return sample(key)[0]
    root=OUT/('surf-'+key)
    rows=json.loads((root/'compare.json').read_bytes())
    assert all(row['valid']=='1' for row in rows)
    for pins in original(key).glob("idle*-pins.txt"):
        if not (root/pins.name).exists():shutil.copyfile(pins,root/pins.name)
    with patch.multiple(q,OUT=root,N=len(rows)):
        return q.poses()

def check(key,trial,mode):
    inputs=frames(key,trial!='old')
    if key in cases:chip=cases[key][2][0]
    else:chip=162
    root=BASE/'final' if trial=='old' else OUT/trial
    with patch.object(q.b,'fold',fold):
        data,tx,cost=run(root,mode,inputs,chip)
    assert all(x[2] and len(x[2])==57344 for x in inputs)
    data['visible']=hashlib.sha256(b''.join(x[2] for x in inputs)).hexdigest()
    data.update(wire=[sum(map(len,row)) for row in tx],thumb=cost,
              seal=[int.from_bytes(next(p for p in row if p[:2]==bytes([225,3]))[27:29],'little') for row in tx])
    if trial!='old' and key!='injected':
        prior=json.loads((OUT/f'old-{key}-release.json').read_bytes())
        assert data['visible']==prior['visible']
        if mode=='debug':
            other=json.loads((OUT/f'{trial}-{key}-release.json').read_bytes())
            assert dict(data,thumb=0)==dict(other,thumb=0)
    (OUT/f'{trial}-{key}-{mode}.json').write_text(json.dumps(data,indent=2))
    print(key,trial,mode,cost,sum(data['wire'][2:]),data['warm_map_bytes'],sum(data['seal'][2:]),data['tiles'][0],flush=True)

if __name__=='__main__':
    for key in sys.argv[2:]:
        for trial in sys.argv[1].split(','):
            for mode in (['release'] if trial=='old' else ['release','debug']):
                check(key,trial,mode)
