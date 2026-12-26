# SPDX-License-Identifier: MIT
"""Check common source eligibility, simultaneous NES traffic and the actual SD files."""
from zipfile import ZipFile,ZIP_DEFLATED
from prepare_fps1372 import OUT,BASE,RTL,NAME,REPO,TREE
from check_fps1368 import sha,prior
from measure_fps1370 import schedule,compare_pins,reconstruct
from package_boards1311 import passed
from package_boards1317 import paths
import json

def package():
    root=OUT/'trial01'
    arm=OUT/'arm01'
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/'docs/nes-fps1372.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    previous=json.loads((REPO/'analysis/nes-fps1371.json').read_bytes())
    hw=json.loads((REPO/'analysis/nes-hardware1371.json').read_bytes())['hardware1371']
    r=dict(edition=1372,archives={},hardware1371=hw,hardware1372=None)
    for folder,fields in ((root,['verified','coverage']),(arm,['checks','timer','fat','prefetch'])):
        for field in fields:r[field]=json.loads((folder/(field+'.json')).read_bytes())
    fit=r['verified']
    assert fit['LAB']<=963 and fit['M9K']<=56 and fit['STA_checks']==57 and fit['min_slack_ns']>0
    assert fit['image_sha256']==sha((root/NAME).read_bytes())
    assert paths(root/'fit')==paths(RTL/'fit')
    for rel in ('nes_live_joint.sv','nes_chr_snapshot.sv','nes_plan_batch206.sv','nes_capture_lease201.sv','nes_native_export203.sv'):
        assert (root/TREE/rel).read_bytes()==(root/'fit/inputs'/rel).read_bytes()
    r['guards']=[passed(root,'checkpoint','cart SPI'),passed(root,'boundary','dual-clock')]
    for family in ('192','mx195','mx195s'):
        r['guards']+=[passed(root,'snapshot-'+family,'M9K'),passed(root,'tile-'+family,'mixed tile')]
    r['samples']={}
    for key in ('u3000','u1470'):
        v=r['samples'][key]={}
        for phase in ('1','2'):
            folder=root/('wide'+phase)
            a,_=schedule(folder,key)
            assert a['active']>0
            a.update(compare_pins(RTL/'wide1'/(key+'-pins.txt'),folder/(key+'-pins.txt')))
            v[phase]=a
        for mode in ('debug','release'):
            rec=reconstruct(key,arm,mode,root/'wide1')
            v[mode]={k:rec[k] for k in ('reconstructed_pixels','reconstructed_mismatches','valid')}
    print(r['samples'],flush=True)
    for mode,rows in r['coverage'].items():
        assert len(rows)==27
        assert sorted(k for k,v in rows.items() if v['group']=='mixed_candidate')==['191','mxr','sh2u']
        assert rows['mxr']['trial_sha256']==sha((root/'fit/inputs/nes_live_joint.sv').read_bytes())
    for k in ('mxr','191','sh2u'):
        assert r['coverage']['debug'][k]==r['coverage']['release'][k]
    for k in ('mxr','mxr192','191','sh2u'):
        for phase in (1,2):
            for early in (0,1):
                r['guards'].append(passed(root,f'export-{k}-{phase}-{early}',f'export1372 early={early} phase={phase}'))
    for name,n in [('before',0),('late',0),('mid',17),('ready',21)]:
        a=r['prefetch'][name]
        assert a['ahead']==[n,n,n,0] and a['output']==r['prefetch']['before']['output']
        assert a['d1']==a['d2']==160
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
        assert files[NAME]==(RTL/NAME).read_bytes()
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        assert sha(fw)==checks[mode]['sha256'] and len(fw)<=212992
        files['firmware.stm']=fw
        files[NAME]=(root/NAME).read_bytes()
        hashes={k:sha(v) for k,v in files.items()}
        changed=sorted(k for k,v in hashes.items() if before[k]!=v)
        assert changed==(['firmware.stm',NAME] if mode=='debug' else [NAME])
        images={k for k in files if k.startswith('nes-') and k.endswith('.bi3')}
        assert len(images)==27 and images==set(prior['installed_images'])
        new=out/info['zip'].replace('1371','1372')
        with ZipFile(new,'w',ZIP_DEFLATED) as z:
            for k,v in files.items():z.writestr('sd2snes/'+k,v)
            z.writestr('README-KO.txt',guide)
            z.writestr('manifest.json',json.dumps(dict(edition=1372,profile=mode,files=hashes),indent=2)+'\n')
        with ZipFile(new) as z:
            assert z.testzip() is None
            assert all('RESTORE' not in k.upper() and not k.lower().endswith(('.nes','.nsv','.srm')) for k in z.namelist())
            assert {k:sha(z.read('sd2snes/'+k)) for k in files}==hashes==json.loads(z.read('manifest.json'))['files']
        r['archives'][mode]=dict(zip=new.name,sha256=sha(new.read_bytes()),flash_sha256=sha(fw),images=27,
            image_bytes=sum(len(files[k]) for k in images),changed=changed)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1372.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])
if __name__=='__main__':package()
