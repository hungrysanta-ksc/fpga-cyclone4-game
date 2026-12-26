# SPDX-License-Identifier: MIT
"""Build two SD roots from the previous validated installation, check all entries."""
from zipfile import ZipFile,ZIP_DEFLATED
from pathlib import Path
import sys,json
from prepare_fps1370 import REPO,OUT,REF,BASE,NAME,TREE
from check_fps1368 import sha,prior
from package_boards1311 import passed
from compare_fps1370 import measure

def package(root,arm):
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/'docs/nes-fps1370.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    previous=json.loads((REPO/'analysis/nes-fps1369.json').read_bytes())
    r=dict(edition=1370,archives={},hardware1368=measure(Path.home()/'Downloads',1368),hardware1370=None)
    for folder,fields in ((root,['verified','service']),(arm,['checks','timer','fat'])):
        for field in fields:r[field]=json.loads((folder/(field+'.json')).read_bytes())
    fit=r['verified']
    assert fit['LAB']<=963 and fit['M9K']<=56 and fit['STA_checks']==57 and fit['min_slack_ns']>0
    assert fit['image_sha256']==sha((root/NAME).read_bytes())
    assert r['service']['fit_paths']==r['service']['control_paths']
    assert len(r['service']['samples'])==2
    for v in r['service']['samples'].values():
        assert all(len(v['phases'][p]['debug']['offset_before_after_ms'])==3 for p in ('1','2'))
    r['guards']=[passed(root,'checkpoint','cart SPI'),passed(root,'boundary','dual-clock')]
    for family in ('192','mx195','mx195s'):
        r['guards']+=[passed(root,'snapshot-'+family,'M9K'),passed(root,'tile-'+family,'mixed tile')]
    for profile,base in (('wide',root),('baseline',REF)):
        for phase in ('1','2'):
            for rel in ('rtl/nes.v','nes_native_arbiter165.sv','nes_rom_service.sv'):
                assert (root/(profile+phase)/TREE/rel).read_bytes()==(base/'fit/inputs'/rel).read_bytes()
    checks,timer=r['checks'],r['timer']
    assert checks['routes']['changed']==0 and checks['menu']['menu_released']
    assert timer['deadline']==6000 and timer['frames']==timer['ea']==5 and timer['receiver']==21
    assert timer['replay']['matching_links']==4 and timer['replay']['stop_cold_replay'] and timer['replay']['identity_rejected']
    assert r['fat']['prior_preserved'] and r['fat']['continuous']==[0,1,2]
    for mode,info in previous['archives'].items():
        path=BASE.parent/'handoff'/info['zip']
        assert sha(path.read_bytes())==info['sha256']
        with ZipFile(path) as z:
            before=json.loads(z.read('manifest.json'))['files']
            files={k:z.read('sd2snes/'+k) for k in before}
        assert {k:sha(v) for k,v in files.items()}==before
        assert files[NAME]==(REF/NAME).read_bytes()
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        assert sha(fw)==checks[mode]['sha256'] and len(fw)<=212992
        files['firmware.stm']=fw
        files[NAME]=(root/NAME).read_bytes()
        hashes={k:sha(v) for k,v in files.items()}
        changed=sorted(k for k,v in hashes.items() if before[k]!=v)
        assert changed==(['firmware.stm',NAME] if mode=='debug' else [NAME])
        images={k for k in files if k.startswith('nes-') and k.endswith('.bi3')}
        assert len(images)==27 and images==set(prior['installed_images'])
        new=out/info['zip'].replace('1369','1370')
        with ZipFile(new,'w',ZIP_DEFLATED) as z:
            for k,v in files.items():z.writestr('sd2snes/'+k,v)
            z.writestr('README-KO.txt',guide)
            z.writestr('manifest.json',json.dumps(dict(edition=1370,profile=mode,files=hashes),indent=2)+'\n')
        with ZipFile(new) as z:
            assert z.testzip() is None
            assert all('RESTORE' not in k.upper() and not k.lower().endswith(('.nes','.nsv','.srm')) for k in z.namelist())
            assert {k:sha(z.read('sd2snes/'+k)) for k in files}==hashes==json.loads(z.read('manifest.json'))['files']
        r['archives'][mode]=dict(zip=new.name,sha256=sha(new.read_bytes()),flash_sha256=sha(fw),images=27,
            image_bytes=sum(len(files[k]) for k in images),changed=changed)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1370.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])
if __name__=='__main__':package(OUT/sys.argv[1],OUT/sys.argv[2])
