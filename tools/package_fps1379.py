# SPDX-License-Identifier: MIT
"""Gate the 1379 forced blank and SPI changes and both SD archives on the selected board and linked ARM checks."""
from zipfile import ZipFile,ZIP_DEFLATED
from prepare_fps1379 import OUT,BASE,LAST,NAME,REPO,RTL,TREE
from check_fps1368 import sha,prior
from decode_cart1155 import decode
import json

from package_boards1311 import passed
from package_nes_kirby1027 import timing
from package_boards1317 import paths
import re

def check_board(root,r):
    # fit04 and fit05 differ only in the serial lane count assertion in board.sdc.
    sim=OUT/'fit04'
    for rel in (TREE,'shared/191','shared/sh2u'):
        for path in (root/rel).glob('*.sv'):
            assert path.read_bytes()==(sim/rel/path.name).read_bytes()
    fit=r['verified']
    assert all(fit[k]==v for k,v in timing(root/'fit').items())
    assert fit['rbf_sha256']==sha((root/'fit/board.rbf').read_bytes())
    assert fit['LAB']<=963 and fit['M9K']<=56 and fit['STA_checks']==57 and fit['min_slack_ns']>0
    assert fit['image_sha256']==sha((root/NAME).read_bytes())
    r['unconstrained']=paths(root/'fit')
    assert r['unconstrained']==paths(RTL/'fit')
    for rel in ('nes_native_capture201.sv','nes_checkpoint_memory.sv','nes_live_joint.sv','nes_chr_snapshot.sv','nes_plan_batch206.sv','nes_capture_lease201.sv','nes_native_export203.sv'):
        assert (root/TREE/rel).read_bytes()==(root/'fit/inputs'/rel).read_bytes()
    r['guards']=[passed(sim,'checkpoint','cart SPI'),passed(sim,'boundary','dual-clock')]
    for family in ('192','mx195','mx195s'):
        r['guards']+=[passed(sim,'shared-snapshot-'+family,'M9K'),passed(sim,'shared-tile-'+family,'mixed tile')]
        r['guards']+=[passed(sim,'snapshot-'+family,'M9K'),passed(sim,'tile-'+family,'mixed tile')]
    for k in ('mxr','mxr192','191','sh2u'):
        for phase in (1,2):
            r['guards'].append(passed(sim,f'mask-pages-{k}-{phase}',f'export1372 early=1 phase={phase}'))
            r['guards'].append(passed(sim,f'pages-{k}-{phase}',f'export1372 early=1 phase={phase}'))
    r['guards'].append(passed(sim,'dots','dots1375'))
    for k in ('mxr','192','191','sh2u'):
        for phase in (1,2):
            r['guards'].append(passed(sim,f'overlap-{k}-{phase}','overlap1375'))

    r['guards'].extend([passed(root,'epoch','epoch1379'),passed(root,'tail','tail1379')])
    log=(root/'tail-vsim.log').read_text(errors='replace')
    r['tail']=[list(map(int,x)) for x in re.findall(r'SUMMARY scene=(\d+) phase=(\d+) v=(\d+) starts=2 drops=(\d+) abort=-?\d+ restart=(\d+)',log)]
    assert sorted(r['tail'])==sorted([s,p,k,int(k!=1379),1082680] for s in range(2) for p in range(2) for k in range(1378,1381))

def package():
    arm=OUT/'arm01'
    root=OUT/'fit05'
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/'docs/nes-fps1379.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    previous=json.loads((REPO/'analysis/nes-fps1378.json').read_bytes())
    hw=json.loads((REPO/'analysis/nes-hardware1378.json').read_bytes())['hardware1378']
    r=dict(edition=1379,archives={},hardware1378=hw,hardware1379=None,
           build=dict(arm=arm.name,board=root.name,baseline=1378),
           scope='ARM links with pin replay, modeled SPI credits and separate CHR/lease RTL. No physical FPS claim.')
    for k in ('checks','timer','fat','loan','banks','pixels-debug','pixels-release','cross','scene','ahead'):
        r[k]=json.loads((arm/(k+'.json')).read_bytes())
    probes=decode((arm/'synthetic.bin').read_bytes(),board=160)['peaks']
    for q in probes:
        assert q['input_probe']['fpga_ticks']['capture_to_offer']==40+q['frame']
    r['injected_stamps']=probes
    r['verified']=json.loads((root/'verified.json').read_bytes())
    check_board(root,r)
    assert r['verified']['image_sha256']==sha((root/NAME).read_bytes())
    for case in r['banks'].values():
        for a,b,c in zip(case['before'],case['after'],case['full'],strict=True):
            assert a['visible']==b['visible']==c['visible']
    for pair in r['scene'].values():
        assert pair['debug']==pair['release']
        assert pair['debug']['reconstructed_pixels']==57344 and not pair['debug']['reconstructed_mismatches']
        assert pair['debug']['screen']==pair['prior']['screen']
    assert len(r['ahead'])==12
    for trial in r['ahead'].values():
        assert trial['before']['output']==trial['after']['output']
    for mode in ('debug','release'):
        row=r['ahead'][mode+'_21000_0']
        assert row['after']['end_us']<row['before']['end_us']
    r['scope_note']='Third tail path labeled v=1380 in raw simulation is a forced re-enable fault injection, not firmware. No physical run.'
    assert r['pixels-debug']==r['pixels-release'] and len(r['pixels-debug'])==9
    assert all(v['reconstructed_pixels']==57344 and v['reconstructed_mismatches']==0 for v in r['pixels-debug'].values())
    assert len(r['banks'])==6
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
        path=LAST/'handoff'/info['zip']
        assert sha(path.read_bytes())==info['sha256']
        with ZipFile(path) as z:
            before=json.loads(z.read('manifest.json'))['files']
            files={k:z.read('sd2snes/'+k) for k in before}
        assert {k:sha(v) for k,v in files.items()}==before
        assert files[NAME]==(RTL/NAME).read_bytes()
        files[NAME]=(root/NAME).read_bytes()
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        assert sha(fw)==checks[mode]['sha256'] and len(fw)<=212992
        assert (b'debug1379' in fw)==(mode=='debug') and b'debug1378' not in fw
        files['firmware.stm']=fw
        hashes={k:sha(v) for k,v in files.items()}
        changed=sorted(k for k,v in hashes.items() if before[k]!=v)
        assert changed==['firmware.stm',NAME]
        images={k for k in files if k.startswith('nes-') and k.endswith('.bi3')}
        assert len(images)==27 and images==set(prior['installed_images'])
        new=out/info['zip'].replace('1378','1379')
        with ZipFile(new,'w',ZIP_DEFLATED) as z:
            for k,v in files.items():z.writestr('sd2snes/'+k,v)
            z.writestr('README-KO.txt',guide)
            z.writestr('manifest.json',json.dumps(dict(edition=1379,profile=mode,files=hashes),indent=2)+'\n')
        with ZipFile(new) as z:
            assert z.testzip() is None
            assert all('RESTORE' not in k.upper() and not k.lower().endswith(('.nes','.nsv','.srm')) for k in z.namelist())
            assert {k:sha(z.read('sd2snes/'+k)) for k in files}==hashes==json.loads(z.read('manifest.json'))['files']
        r['archives'][mode]=dict(zip=new.name,sha256=sha(new.read_bytes()),flash_sha256=sha(fw),images=27,
            image_bytes=sum(len(files[k]) for k in images),changed=changed)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1379.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])
if __name__=='__main__':package()
