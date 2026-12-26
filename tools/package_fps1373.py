# SPDX-License-Identifier: MIT
"""Check common source eligibility, simultaneous NES traffic and the actual SD files."""
from zipfile import ZipFile,ZIP_DEFLATED
from prepare_fps1373 import OUT,BASE,RTL,NAME,REPO,TREE
from check_fps1368 import sha,prior
from measure_fps1370 import schedule,compare_pins
from package_boards1311 import passed
from package_boards1317 import paths
import json

def package():
    root=OUT/'fit01'
    arm=OUT/'arm12'
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/'docs/nes-fps1373.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    previous=json.loads((REPO/'analysis/nes-fps1372.json').read_bytes())
    hw=json.loads((REPO/'analysis/nes-hardware1372.json').read_bytes())['hardware1372']
    r=dict(edition=1373,archives={},hardware1372=hw,hardware1373=None)
    for folder,fields in ((root,['verified']),(arm,['checks','timer','fat','loan','dma','banks','pixels-debug','pixels-release','cross','paced'])):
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
    for key in ('u844','u849','u854','u3000','u1470'):
        v=r['samples'][key]={}
        ref=(OUT/'trial01' if int(key[1:])<1000 else RTL)/'wide1'
        for phase in (('1',) if key in ('u844','u854') else ('1','2')):
            folder=root/('wide'+phase)
            a,_=schedule(folder,key)
            assert a['active']>0
            a.update(compare_pins(ref/(key+'-pins.txt'),folder/(key+'-pins.txt')))
            v[phase]=a
    for k in ('mxr','mxr192','191','sh2u'):
        for phase in (1,2):
            r['guards'].append(passed(root,f'pages-{k}-{phase}',f'export1372 early=1 phase={phase}'))
    r['build']=dict(arm=arm.name,board=root.name,baseline=1372,shared_logic_only=['191','sh2u'])
    r['scope']='Real ARM, fixed tile apertures on 65816, modeled SPI pacing, synthetic credit timing. No physical FPS. Phase tests are RTL pin captures with competing ROM traffic.'
    assert r['pixels-debug']==r['pixels-release'] and len(r['pixels-debug'])==9
    assert all(v['reconstructed_pixels']==57344 and v['reconstructed_mismatches']==0 for v in r['pixels-debug'].values())
    assert len(r['paced'])==20 and len(r['dma'])==10 and len(r['banks'])==5
    assert len(r['cross'])==9 and r['cross']['scroll']['debug']['stop']
    for pair in r['loan'].values():
        assert pair['before']['d1']==pair['before']['d2']==pair['after']['d1']==pair['after']['d2']
    assert max(r['loan']['100_-1']['after']['first_minus_seal'])<0
    r['input']=[a for a in json.loads((OUT/'capture/writes.json').read_text()) if a[3]]
    assert sum(a[3] for a in r['input'] if 846<=a[0]<=848)==4096
    from statistics import mean
    r['paced_summary']={}
    for k in r['banks']:
        rows=[v for name,v in r['paced'].items() if name.startswith(k)]
        assert len(rows)==4
        r['paced_summary'][k]={f:{m:round(mean(row[f][m] for row in rows),4)
                              for m in ['seal_to_ack_ms','ack_interval_ms','dma_bytes']} for f in ('before','after')}
    for label in ('entry','exit','held'):
        vals=r['paced_summary'][label]
        for key in ('seal_to_ack_ms','ack_interval_ms','dma_bytes'):
            assert vals['after'][key]<vals['before'][key]
    for key in ('entry4000','exit4000','late0'):
        pair=r['paced'][key]
        assert pair['before']['ack_interval_ms']-pair['after']['ack_interval_ms']>15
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
        files[NAME]=(root/NAME).read_bytes()
        hashes={k:sha(v) for k,v in files.items()}
        changed=sorted(k for k,v in hashes.items() if before[k]!=v)
        assert changed==['firmware.stm',NAME]
        images={k for k in files if k.startswith('nes-') and k.endswith('.bi3')}
        assert len(images)==27 and images==set(prior['installed_images'])
        new=out/info['zip'].replace('1372','1373')
        with ZipFile(new,'w',ZIP_DEFLATED) as z:
            for k,v in files.items():z.writestr('sd2snes/'+k,v)
            z.writestr('README-KO.txt',guide)
            z.writestr('manifest.json',json.dumps(dict(edition=1373,profile=mode,files=hashes),indent=2)+'\n')
        with ZipFile(new) as z:
            assert z.testzip() is None
            assert all('RESTORE' not in k.upper() and not k.lower().endswith(('.nes','.nsv','.srm')) for k in z.namelist())
            assert {k:sha(z.read('sd2snes/'+k)) for k in files}==hashes==json.loads(z.read('manifest.json'))['files']
        r['archives'][mode]=dict(zip=new.name,sha256=sha(new.read_bytes()),flash_sha256=sha(fw),images=27,
            image_bytes=sum(len(files[k]) for k in images),changed=changed)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1373.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])
if __name__=='__main__':package()
