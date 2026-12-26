# SPDX-License-Identifier: MIT
"""Gate the 1377 common CHR path and both SD archives on the selected board and linked ARM checks."""
from zipfile import ZipFile,ZIP_DEFLATED
from prepare_fps1377 import OUT,BASE,OLD,NAME,REPO,RTL,TREE
from package_boards1311 import passed
from package_nes_kirby1027 import timing
from package_boards1317 import paths
import re
from check_fps1368 import sha,prior
from decode_cart1155 import decode
import json

def package():
    arm=OUT/'arm01'
    root=OUT/'fit01'
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/'docs/nes-fps1377.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    previous=json.loads((REPO/'analysis/nes-fps1376.json').read_bytes())
    hw=json.loads((REPO/'analysis/nes-hardware1376.json').read_bytes())['hardware1376']
    r=dict(edition=1377,archives={},hardware1376=hw,hardware1377=None,
           build=dict(arm=arm.name,board=root.name,baseline=1376),
           scope='Matched CHR store/mask traces with actual snapshot and lease RTL, modeled geometry and END. Linked ARM rendering checked separately. No physical FPS claim.')
    for k in ('checks','timer','fat','loan','banks','pixels-debug','pixels-release','cross'):
        r[k]=json.loads((arm/(k+'.json')).read_bytes())
    probes=decode((arm/'synthetic.bin').read_bytes(),board=160)['peaks']
    for q in probes:
        assert q['input_probe']['fpga_ticks']['capture_to_offer']==40+q['frame']
    r['injected_stamps']=probes
    r['verified']=json.loads((root/'verified.json').read_bytes())
    stores=json.loads((OUT/'capture/writes.json').read_bytes())
    r['writes']={}
    for start in (846,3044):
        group=[a for a in stores if start<=a[0]<start+3]
        assert [a[1] for a in group]==list(range(4096)) and all(a[4]==0 for a in group)
        for fr in range(start,start+3):
            a=[q for q in group if q[0]==fr]
            r['writes'][fr]=dict(count=len(a),first_dot=a[0][3],last_dot=a[-1][3])
    text=(root/'burst-vsim.log').read_text(errors='replace')
    r['trace']=[line.split('# ')[-1] for line in text.splitlines() if re.search(r'(ADMIT|DROP|SUMMARY) scene=',line)]
    r['summaries']=[dict((key,int(val)) for key,val in re.findall(r'(\w+)=(\d+)',line)) for line in r['trace'] if line.startswith('SUMMARY ')]
    assert len(r['summaries'])==12
    for row in r['summaries']:
        expected=2 if (row['scene'],row['phase'])==(1,0) else 3
        assert row['drops']==(expected if row['v']==1376 else 1)
        assert row['restart']==1082680
        if row['v']==1377:assert row['abort']==1+1000*row['phase']
    for mode in ('debug','release'):
        file=mode+'/link/src/nes_native_sink165.c'
        assert (arm/file).read_bytes()==(BASE/file).read_bytes()
    for name,group in r['banks'].items():
        assert group['before']==group['after'],name
    fit=r['verified']
    assert all(fit[k]==v for k,v in timing(root/'fit').items())
    assert fit['rbf_sha256']==sha((root/'fit/board.rbf').read_bytes())
    assert fit['LAB']<=963 and fit['M9K']<=56 and fit['STA_checks']==57 and fit['min_slack_ns']>0
    assert fit['image_sha256']==sha((root/NAME).read_bytes())
    r['unconstrained']=paths(root/'fit')
    assert r['unconstrained']==paths(RTL/'fit')
    for rel in ('nes_native_capture201.sv','nes_checkpoint_memory.sv','nes_live_joint.sv','nes_chr_snapshot.sv','nes_plan_batch206.sv','nes_capture_lease201.sv','nes_native_export203.sv'):
        assert (root/TREE/rel).read_bytes()==(root/'fit/inputs'/rel).read_bytes()
    r['guards']=[passed(root,'checkpoint','cart SPI'),passed(root,'boundary','dual-clock')]
    for family in ('192','mx195','mx195s'):
        r['guards']+=[passed(root,'shared-snapshot-'+family,'M9K'),passed(root,'shared-tile-'+family,'mixed tile')]
        r['guards']+=[passed(root,'snapshot-'+family,'M9K'),passed(root,'tile-'+family,'mixed tile')]
    r['guards']+=[passed(root,'stores','stores1376'),passed(root,'burst','burst1377')]
    for rel in ('nes_chr_snapshot.sv','nes_plan_batch206.sv','nes_source_tile192.sv','sink-program.hex'):
        assert (root/TREE/rel).read_bytes()==(RTL/TREE/rel).read_bytes()
    for k in ('mxr','mxr192','191','sh2u'):
        for phase in (1,2):
            r['guards'].append(passed(root,f'mask-pages-{k}-{phase}',f'export1372 early=1 phase={phase}'))
            r['guards'].append(passed(root,f'pages-{k}-{phase}',f'export1372 early=1 phase={phase}'))
    r['guards'].append(passed(root,'dots','dots1375'))
    for k in ('mxr','192','191','sh2u'):
        for phase in (1,2):
            r['guards'].append(passed(root,f'overlap-{k}-{phase}','overlap1375'))
    assert r['pixels-debug']==r['pixels-release'] and len(r['pixels-debug'])==9
    assert all(v['reconstructed_pixels']==57344 and v['reconstructed_mismatches']==0 for v in r['pixels-debug'].values())
    assert len(r['banks'])==5
    assert len(r['cross'])==9 and r['cross']['scroll']['debug']['stop']
    for pair in r['loan'].values():
        assert pair['before']['d1']==pair['before']['d2']==pair['after']['d1']==pair['after']['d2']
    assert max(r['loan']['100_-1']['after']['first_minus_seal'])<0
    checks,timer=r['checks'],r['timer']
    assert checks['routes']['changed']==0 and checks['menu']['menu_released']
    assert timer['deadline']==6000 and timer['frames']==timer['ea']==5 and timer['receiver']==21
    assert timer['replay']['matched_mode_pairs']==2 and timer['replay']['stop_cold_replay'] and timer['replay']['identity_rejected']
    assert r['fat']['prior_preserved'] and r['fat']['continuous']==[0,1,2]
    for mode,info in previous['archives'].items():
        path=OLD/'handoff'/info['zip']
        assert sha(path.read_bytes())==info['sha256']
        with ZipFile(path) as z:
            before=json.loads(z.read('manifest.json'))['files']
            files={k:z.read('sd2snes/'+k) for k in before}
        assert {k:sha(v) for k,v in files.items()}==before
        assert files[NAME]==(RTL/NAME).read_bytes()
        files[NAME]=(root/NAME).read_bytes()
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        assert sha(fw)==checks[mode]['sha256'] and len(fw)<=212992
        old_fw=files['firmware.stm']
        assert len(old_fw)==len(fw)
        delta=[i for i in range(20,len(fw)) if fw[i]!=old_fw[i]]
        if mode=='release':assert not delta
        else:assert len(delta)==10 and b'debug1377' in fw and b'debug1376' not in fw
        files['firmware.stm']=fw
        hashes={k:sha(v) for k,v in files.items()}
        changed=sorted(k for k,v in hashes.items() if before[k]!=v)
        assert changed==['firmware.stm',NAME]
        images={k for k in files if k.startswith('nes-') and k.endswith('.bi3')}
        assert len(images)==27 and images==set(prior['installed_images'])
        new=out/info['zip'].replace('1376','1377')
        with ZipFile(new,'w',ZIP_DEFLATED) as z:
            for k,v in files.items():z.writestr('sd2snes/'+k,v)
            z.writestr('README-KO.txt',guide)
            z.writestr('manifest.json',json.dumps(dict(edition=1377,profile=mode,files=hashes),indent=2)+'\n')
        with ZipFile(new) as z:
            assert z.testzip() is None
            assert all('RESTORE' not in k.upper() and not k.lower().endswith(('.nes','.nsv','.srm')) for k in z.namelist())
            assert {k:sha(z.read('sd2snes/'+k)) for k in files}==hashes==json.loads(z.read('manifest.json'))['files']
        r['archives'][mode]=dict(zip=new.name,sha256=sha(new.read_bytes()),flash_sha256=sha(fw),images=27,
            image_bytes=sum(len(files[k]) for k in images),changed=changed)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1377.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])
if __name__=='__main__':package()
