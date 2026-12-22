# SPDX-License-Identifier: MIT
"""Audit the 32 -> 31 -> 30 image transition, including the intermediate MMC5 fix."""
from prepare_boards1362 import OUT,PROBES,REPO
from package_boards1311 import sha,decode
from zipfile import ZipFile
import json

def review():
    prior={}
    audit={}
    for n in (1357,1359,1360,1361):
        data=json.loads((REPO/f'analysis/nes-boards{n}.json').read_bytes())
        row=audit[n]=dict(fit={k:data['fit'][k] for k in ('LE','LAB','M9K','min_slack_ns')})
        if n in (1359,1361):
            assert len(data['saves'])==6 and all(v['bidirectional'] for v in data['saves'].values())
            row['save_checks']=list(data['saves'])
        if n==1360:
            row['row_guards']=data['capacity']
        for mode,meta in data['archives'].items():
            p=PROBES/f'nes-window{n}/handoff'/meta['zip']
            assert sha(p.read_bytes())==meta['sha256']
            with ZipFile(p) as z:
                files=json.loads(z.read('manifest.json'))['files']
                blobs={k:z.read('sd2snes/'+k) for k in data['installed_images']}
                assert all(sha(z.read('sd2snes/'+k))==v for k,v in files.items())
                assert {k for k in files if k.startswith('nes-') and k.endswith('.bi3')}==set(blobs)
                assert len(set(map(sha,blobs.values())))==len(blobs)==meta['images']
                assert len({len(decode(v)) for v in blobs.values()})==1
                assert sum(map(len,blobs.values()))==meta['image_bytes']
            record=row[mode]=dict(images=len(blobs),image_bytes=meta['image_bytes'],sha256=meta['sha256'])
            if mode in prior:
                old=prior[mode]
                removed,changed={1359:({'ex5w','m5r'},'x5u'),1360:(set(),'x5u'),1361:({'mcu','hkrom'},'m36')}[n]
                assert old.keys()-blobs.keys()=={'nes-'+k+'.bi3' for k in removed}
                delta=[k for k,v in blobs.items() if v!=old.get(k)]
                assert delta==['nes-'+changed+'.bi3']
                record.update(removed=sorted(removed),changed=delta,unchanged=len(blobs)-1,
                              saved_bytes=sum(map(len,old.values()))-meta['image_bytes'])
            prior[mode]=blobs
    for m in prior:
        assert audit[1357][m]['image_bytes']-audit[1361][m]['image_bytes']==768535
    return audit

if __name__=='__main__':
    result=review()
    (OUT/'review.json').write_text(json.dumps(result,indent=2))
    print('PASS 8 archives',sum(row[m]['images'] for row in result.values() for m in ('debug','release')))
