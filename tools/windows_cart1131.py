"""Identify shared capture logic by deployed RBF and exact archived RTL, not profile names."""
from collections import Counter
from zipfile import ZipFile
import json,re
from hashlib import sha256
from play_cart1131 import BASE,OUT,PRIOR,ROOT
from nes_cf68_pair_preflight import decode

def digest(data):
    return sha256(data).hexdigest()

def scan():
    routes={}
    for p in sorted(OUT.parent.glob('nes-*')):
        if not re.search(r'10[4-9]\d|11[0-2]\d|1130',p.name):continue
        for image in p.glob('*/board.rbf'):
            rtl=image.parent/'inputs/nes_native_raster181.sv'
            if not rtl.is_file():continue
            routes[digest(image.read_bytes())]=rtl
    old=(BASE/'tf/nes_native_raster181.sv').read_bytes()
    new=(OUT/'tf/nes_native_raster181.sv').read_bytes()
    assert old!=new
    prev=json.loads((ROOT/'analysis/nes-cart1130.json').read_bytes())
    result={}
    for mode,archive in prev['archives'].items():
        with ZipFile(PRIOR/archive['zip']) as sd:
            for name,checksum in archive['files'].items():
                if not name.startswith('nes-') or not name.endswith('.bi3'):continue
                data=sd.read('sd2snes/'+name)
                assert checksum==digest(data)
                rbf=digest(decode(data))
                f=routes.get(rbf)
                src=f.read_bytes() if f else None
                kind='unknown'
                if src is not None:
                    if src==old:kind='same_as_old_tf'
                    elif src==new:kind='same_as_new_tf'
                    elif b'{2{line_mask[1]}}' in src and b"8'hef)!=8'h08" in src:kind='coupled_mask'
                    elif b'line_mask[2:1]' in src:kind='separate_bits'
                    elif b'display_mask[4] && display_mask[2]!=display_mask[1]' in src:kind='coupled_mask'
                    elif b'display_mask[4] && !display_mask[2] && display_mask[1]' in src:kind='sprite_left_required'
                    else:kind='review'
                result[mode+'/'+name]=dict(rbf=rbf,capture=kind,source_sha=digest(src) if src is not None else None)
    assert all(result[m+'/nes-tf.bi3']['capture']=='same_as_old_tf' for m in prev['archives'])
    assert not any(r['capture'] in ('unknown','review') for r in result.values())
    (OUT/'windows.json').write_text(json.dumps(result,indent=2))
    print(Counter(x['capture'] for n,x in result.items() if n.startswith('release/')))
    print([n for n,x in result.items() if n.startswith('debug/') and x['capture']!=result[n.replace('debug/','release/')]['capture']])
    for kind in sorted({x['capture'] for x in result.values()}):
        print(kind,','.join(n[:-4] for n,r in result.items() if r['capture']==kind and n.startswith('release/')))

if __name__=='__main__':scan()
