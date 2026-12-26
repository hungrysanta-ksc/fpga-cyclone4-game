# SPDX-License-Identifier: MIT
"""Keep the 1365 installed files byte-for-byte except for one debug firmware."""
from zipfile import ZipFile,ZIP_DEFLATED
from pathlib import Path
import json,sys
from check_fps1368 import OUT,REPO,prior,sha
from report_fps1368 import report
def package(arm,edition=1368,work=OUT):
    out=work/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/f'docs/nes-fps{edition}.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    checks=json.loads((arm/'checks.json').read_bytes())
    timer=json.loads((arm/'timer.json').read_bytes())
    assert timer['deadline']==6000 and timer['frames']==timer['ea']==5
    assert timer['replay']['matching_links']==4 and timer['replay']['stop_cold_replay']
    assert checks['routes']['changed']==0 and checks['menu']['menu_released']
    r=dict(edition=edition,arm=checks,synthetic=timer,archives={})
    if edition==1369:
        r['fat16']=json.loads((arm/'fat.json').read_bytes())
        assert r['fat16']['prior_preserved'] and r['fat16']['continuous']==[0,1,2]
        assert timer['receiver']==21
        r['baseline']=json.loads((REPO/'analysis/nes-hardware1368.json').read_bytes())['fps']
        r['baseline_edition']=1368
    else:
        assert edition==1368
        history=report(Path.home()/'Downloads',1365,' (3)')
        assert history['windows']['1-60']['frames']==474 and history['first60_fps'] is None
        r['baseline']=history
    for mode,info in prior['archives'].items():
        path=OUT.parent/'nes-window1365/handoff'/info['zip']
        assert sha(path.read_bytes())==info['sha256']
        with ZipFile(path) as z:
            before=json.loads(z.read('manifest.json'))['files']
            files={k:z.read('sd2snes/'+k) for k in before}
        assert {k:sha(v) for k,v in files.items()}==before
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        assert sha(fw)==checks[mode]['sha256'] and len(fw)<=212992
        files['firmware.stm']=fw
        hashes={k:sha(v) for k,v in files.items()}
        changed=[k for k,v in hashes.items() if before[k]!=v]
        assert changed==(['firmware.stm'] if mode=='debug' else [])
        images={k for k in files if k.startswith('nes-') and k.endswith('.bi3')}
        assert len(images)==27 and images==set(prior['installed_images'])
        new=out/info['zip'].replace('1365',str(edition))
        with ZipFile(new,'w',ZIP_DEFLATED) as z:
            for k,v in files.items():z.writestr('sd2snes/'+k,v)
            z.writestr('README-KO.txt',guide)
            z.writestr('manifest.json',json.dumps(dict(edition=edition,profile=mode,files=hashes),indent=2)+'\n')
        with ZipFile(new) as z:
            assert z.testzip() is None
            assert all('RESTORE' not in k.upper() and not k.lower().endswith(('.nes','.nsv')) for k in z.namelist())
            assert {k:sha(z.read('sd2snes/'+k)) for k in files}==json.loads(z.read('manifest.json'))['files']
        r['archives'][mode]=dict(zip=new.name,sha256=sha(new.read_bytes()),flash_sha256=sha(fw),images=27,
            image_bytes=sum(len(files[k]) for k in images),changed=changed)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/f'analysis/nes-fps{edition}.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])
if __name__=='__main__':package(OUT/sys.argv[1])
