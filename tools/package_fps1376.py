# SPDX-License-Identifier: MIT
"""Gate the 1376 common CHR path and both SD archives on the selected board and linked ARM checks."""
from zipfile import ZipFile,ZIP_DEFLATED
from prepare_fps1376 import OUT,BASE,OLD,NAME,REPO,RTL,TREE
from package_boards1311 import passed
from package_nes_kirby1027 import timing
from package_boards1317 import paths
from measure_fps1370 import schedule
from check_fps1368 import sha,prior
from decode_cart1155 import decode
import json

def package():
    arm=OUT/'arm06'
    root=OUT/'fit01'
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/'docs/nes-fps1376.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    previous=json.loads((REPO/'analysis/nes-fps1375.json').read_bytes())
    hw=json.loads((REPO/'analysis/nes-hardware1375.json').read_bytes())['hardware1375']
    r=dict(edition=1376,archives={},hardware1375=hw,hardware1376=None,
           build=dict(arm=arm.name,board=root.name,baseline=1375),
           scope='Directed 7:257 admission and asynchronous plan retirement. Separate ROM contention, pin replay and linked ARM pixel checks. Physical FPS pending.')
    for k in ('checks','timer','fat','loan','banks','pixels-debug','pixels-release','cross'):
        r[k]=json.loads((arm/(k+'.json')).read_bytes())
    probes=decode((arm/'synthetic.bin').read_bytes(),board=160)['peaks']
    for q in probes:
        assert q['input_probe']['fpga_ticks']['capture_to_offer']==40+q['frame']
    r['injected_stamps']=probes
    r['verified']=json.loads((root/'verified.json').read_bytes())
    r['gate']=json.loads((arm/'gate01/result.json').read_bytes())
    r['entry']=json.loads((arm/'entry/result.json').read_bytes())
    r['moving']=json.loads((arm/'moving/result.json').read_bytes())
    assert len(r['gate'])==14
    for key,pair in r['gate'].items():
        a,b=pair['before'],pair['after']
        for v in (a,b):
            v['issue_to_ack_ms']=round(v['ack_interval_ms']-v['issued_seal_us']/1000,5)
        assert all(a['ports'][k]==b['ports'][k] for k in ('24','34','4'))
        assert a['first_d1_us']==b['first_d1_us'] and b['last_dma_line']<=246
        assert b['first_to_seal_ms']<a['first_to_seal_ms']
        assert b['issue_to_ack_ms']<a['issue_to_ack_ms']
        if key.endswith('-3000'):
            assert 16<a['ack_interval_ms']-b['ack_interval_ms']<17
            assert b['seal_to_ack_ms']<3 and b['last_ack_line']<=261
    r['gate_scope']='Identical input-ready time, replay of 1375 ROM slots, modeled SPI and four credits, linked ARM and Mesen 65816. Last DMA line is its start. Not physical FPS.'
    stores=json.loads((OUT/'capture/writes.json').read_bytes())
    assert sorted(i[1] for i in stores)==list(range(4096))
    r['writes']={fr:dict(count=len(a),last_dot=a[-1][3]) for fr in (846,847,848) if (a:=[v for v in stores if v[0]==fr])}
    r['free_rescan_clocks']=[4097,0]
    fit=r['verified']
    assert all(fit[k]==v for k,v in timing(root/'fit').items())
    assert fit['rbf_sha256']==sha((root/'fit/board.rbf').read_bytes())
    assert fit['LAB']<=963 and fit['M9K']<=56 and fit['STA_checks']==57 and fit['min_slack_ns']>0
    assert fit['image_sha256']==sha((root/NAME).read_bytes())
    r['unconstrained']=paths(root/'fit')
    assert r['unconstrained']==paths(RTL/'fit')
    for rel in ('nes_checkpoint_memory.sv','nes_live_joint.sv','nes_chr_snapshot.sv','nes_plan_batch206.sv','nes_capture_lease201.sv','nes_native_export203.sv'):
        assert (root/TREE/rel).read_bytes()==(root/'fit/inputs'/rel).read_bytes()
    r['guards']=[passed(root,'checkpoint','cart SPI'),passed(root,'boundary','dual-clock')]
    for family in ('192','mx195','mx195s'):
        r['guards']+=[passed(root,'shared-snapshot-'+family,'M9K'),passed(root,'shared-tile-'+family,'mixed tile')]
        r['guards']+=[passed(root,'snapshot-'+family,'M9K'),passed(root,'tile-'+family,'mixed tile')]
    r['guards'].append(passed(root,'stores','stores1376'))
    r['rom_slots_replayed_from_1375']={}
    for rel in ('nes_plan_batch206.sv','nes_source_tile192.sv','sink-program.hex'):
        assert (root/TREE/rel).read_bytes()==(RTL/TREE/rel).read_bytes()
    for phase in ('1','2'):
        a,slots=schedule(RTL/('wide'+phase),'u3000')
        assert a['active']>0
        r['rom_slots_replayed_from_1375'][phase]=a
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
        files['firmware.stm']=fw
        hashes={k:sha(v) for k,v in files.items()}
        changed=sorted(k for k,v in hashes.items() if before[k]!=v)
        assert changed==['firmware.stm',NAME]
        images={k for k in files if k.startswith('nes-') and k.endswith('.bi3')}
        assert len(images)==27 and images==set(prior['installed_images'])
        new=out/info['zip'].replace('1375','1376')
        with ZipFile(new,'w',ZIP_DEFLATED) as z:
            for k,v in files.items():z.writestr('sd2snes/'+k,v)
            z.writestr('README-KO.txt',guide)
            z.writestr('manifest.json',json.dumps(dict(edition=1376,profile=mode,files=hashes),indent=2)+'\n')
        with ZipFile(new) as z:
            assert z.testzip() is None
            assert all('RESTORE' not in k.upper() and not k.lower().endswith(('.nes','.nsv','.srm')) for k in z.namelist())
            assert {k:sha(z.read('sd2snes/'+k)) for k in files}==hashes==json.loads(z.read('manifest.json'))['files']
        r['archives'][mode]=dict(zip=new.name,sha256=sha(new.read_bytes()),flash_sha256=sha(fw),images=27,
            image_bytes=sum(len(files[k]) for k in images),changed=changed)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1376.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])
if __name__=='__main__':package()
