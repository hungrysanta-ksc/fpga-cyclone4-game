# SPDX-License-Identifier: MIT
"""Build the validated 1371 SD roots. Same 27 board images as 1370."""
from zipfile import ZipFile,ZIP_DEFLATED
from prepare_fps1371 import OUT,BASE,RTL,NAME,REPO
from check_fps1368 import sha,prior
import re,json

def package():
    arm=OUT/'arm03'
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/'docs/nes-fps1371.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    previous=json.loads((REPO/'analysis/nes-fps1370.json').read_bytes())
    hw=json.loads((REPO/'analysis/nes-hardware1370.json').read_bytes())['hardware1370']
    r=dict(edition=1371,archives={},hardware1370=hw,hardware1371=None)
    for field in ('checks','timer','fat','service','dma','polls','grants'):
        r[field]=json.loads((arm/(field+'.json')).read_bytes())
    log=(OUT/'spi01/sim.log').read_text(errors='replace')
    hits=re.findall(r'# PASS phase=(\d+) half_ps=(\d+)',log)
    assert hits==[(str(i),str(190476 if i<8 else 95238)) for i in range(16)] and 'Errors: 0,' in log
    r['spi_rtl_phases']=hits
    model=r['service']['debug']
    assert model==r['service']['release'] and model['page_epoch']
    for key,n in [('late',4),('early',2)]:
        assert model[key]['pixel_mismatches']==[0]*n
        for row in model[key]['pairs'][2:]:
            assert row['before']['visual_sha256']==row['after']['visual_sha256']
            assert row['before']['obj']>0 and row['after']['obj']==0
        for delay in ('0','8000'):
            entry=r['dma'][key+delay]
            assert entry['after']['ack_interval_ms']<entry['before']['ack_interval_ms']
            assert entry['after']['last_ack_line']<=246
        for group in r['grants'][key].values():
            a,b=[group[version][2] for version in ('1370','1371')]
            assert a['ram']==b['ram'] and a['rom']>b['rom'] and a['commit_to_seal_ms']>b['commit_to_seal_ms']
    assert r['polls']['100']['1371']['ahead']==[21]*4
    assert r['polls']['2']['1371']['ahead']==[17]*4
    checks,timer=r['checks'],r['timer']
    assert checks['routes']['changed']==0 and checks['menu']['menu_released']
    assert timer['deadline']==6000 and timer['frames']==timer['ea']==5 and timer['receiver']==21
    assert timer['replay']['matched_mode_pairs']==2 and timer['replay']['stop_cold_replay'] and timer['replay']['identity_rejected']
    assert r['fat']['prior_preserved'] and r['fat']['continuous']==[0,1,2]
    for mode,info in previous['archives'].items():
        path=BASE.parent/'handoff'/info['zip']
        assert sha(path.read_bytes())==info['sha256']
        with ZipFile(path) as z:
            before=json.loads(z.read('manifest.json'))['files']
            files={k:z.read('sd2snes/'+k) for k in before}
        assert {k:sha(v) for k,v in files.items()}==before
        assert files[NAME]==(RTL/NAME).read_bytes()
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        assert sha(fw)==checks[mode]['sha256'] and len(fw)<=212992
        files['firmware.stm']=fw
        hashes={k:sha(v) for k,v in files.items()}
        changed=sorted(k for k,v in hashes.items() if before[k]!=v)
        assert changed==['firmware.stm']
        images={k for k in files if k.startswith('nes-') and k.endswith('.bi3')}
        assert len(images)==27 and images==set(prior['installed_images'])
        new=out/info['zip'].replace('1370','1371')
        with ZipFile(new,'w',ZIP_DEFLATED) as z:
            for k,v in files.items():z.writestr('sd2snes/'+k,v)
            z.writestr('README-KO.txt',guide)
            z.writestr('manifest.json',json.dumps(dict(edition=1371,profile=mode,files=hashes),indent=2)+'\n')
        with ZipFile(new) as z:
            assert z.testzip() is None
            assert all('RESTORE' not in k.upper() and not k.lower().endswith(('.nes','.nsv','.srm')) for k in z.namelist())
            assert {k:sha(z.read('sd2snes/'+k)) for k in files}==hashes==json.loads(z.read('manifest.json'))['files']
        r['archives'][mode]=dict(zip=new.name,sha256=sha(new.read_bytes()),flash_sha256=sha(fw),images=27,
            image_bytes=sum(len(files[k]) for k in images),changed=changed)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1371.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])
if __name__=='__main__':package()
