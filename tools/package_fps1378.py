# SPDX-License-Identifier: MIT
"""Gate the 1378 common split-line planner and both SD archives on the selected board and linked ARM checks."""
from zipfile import ZipFile,ZIP_DEFLATED
from prepare_fps1378 import OUT,BASE,OLD,NAME,REPO
from check_fps1368 import sha,prior
from decode_cart1155 import decode
import json

def package():
    arm=OUT/'arm07'
    root=OLD/'fit01'
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/'docs/nes-fps1378.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    previous=json.loads((REPO/'analysis/nes-fps1377.json').read_bytes())
    hw=json.loads((REPO/'analysis/nes-hardware1377.json').read_bytes())['hardware1377']
    r=dict(edition=1378,archives={},hardware1377=hw,hardware1378=None,
           build=dict(arm=arm.name,board='1377/'+root.name,baseline=1377),
           scope='ARM links with pin replay, modeled SPI credits and Mesen 65816 callbacks. No physical FPS claim.')
    for k in ('checks','timer','fat','loan','banks','pixels-debug','pixels-release','cross','guards','samples',
              'ordinary','boundary','seq2940','seq2955','seq2970','seq2880'):
        r[k]=json.loads((arm/(k+'.json')).read_bytes())
    probes=decode((arm/'synthetic.bin').read_bytes(),board=160)['peaks']
    for q in probes:
        assert q['input_probe']['fpga_ticks']['capture_to_offer']==40+q['frame']
    r['injected_stamps']=probes
    r['verified']=json.loads((root/'verified.json').read_bytes())
    assert r['verified']==previous['verified']
    assert r['verified']['image_sha256']==sha((root/NAME).read_bytes())
    for case in r['banks'].values():
        for a,b,c in zip(case['before'],case['after'],case['full'],strict=True):
            assert a['visible']==b['visible']==c['visible']
    assert len(r['samples'])==5
    for key,pair in r['samples'].items():
        assert pair['debug']==pair['release']
        assert pair['debug']['reconstructed_pixels']==57344
        assert pair['debug']['screen']==pair['previous']['screen']
        assert pair['debug']['reconstructed_mismatches']==pair['previous']['reconstructed_mismatches']==(41 if key=='u2940' else 0)
    r['known_pin_differences']={'u2940':'41 pixels in rows 192-206 in both links and prior 1377. Reconstructed screen hashes identical. Cause open.'}
    assert {k:v['raw_output'] for k,v in r['guards'].items()}==dict(single=0,first=1,last=1,cross=0,full=1)
    def summary(v):
        return {str(n):sum(x['vb']==n for x in v.values()) for n in sorted(set(x['vb'] for x in v.values()))}
    r['intervals']={}
    for label in ('ordinary','boundary'):
        group=r[label]
        r['intervals'][label]=[summary(group[tag]['delays']) for tag in ('before','after')]
        assert max(row['line'] for row in group['after']['delays'].values())<=246
    for label in ('seq2940','seq2955','seq2970','seq2880'):
        pair=r[label]
        for mode in ('debug','release'):
            a,b=[pair[tag+mode]['results'] for tag in ('before','after')]
            assert a.keys()==b.keys() and len(a)==6
            r['intervals'][label+mode]=[summary(x) for x in (a,b)]
    assert sum(r['intervals']['seq2955'+m][1]['2'] for m in ('debug','release'))==11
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
        path=OLD/'handoff'/info['zip']
        assert sha(path.read_bytes())==info['sha256']
        with ZipFile(path) as z:
            before=json.loads(z.read('manifest.json'))['files']
            files={k:z.read('sd2snes/'+k) for k in before}
        assert {k:sha(v) for k,v in files.items()}==before
        assert files[NAME]==(root/NAME).read_bytes()
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        assert sha(fw)==checks[mode]['sha256'] and len(fw)<=212992
        assert (b'debug1378' in fw)==(mode=='debug') and b'debug1377' not in fw
        files['firmware.stm']=fw
        hashes={k:sha(v) for k,v in files.items()}
        changed=sorted(k for k,v in hashes.items() if before[k]!=v)
        assert changed==['firmware.stm']
        images={k for k in files if k.startswith('nes-') and k.endswith('.bi3')}
        assert len(images)==27 and images==set(prior['installed_images'])
        new=out/info['zip'].replace('1377','1378')
        with ZipFile(new,'w',ZIP_DEFLATED) as z:
            for k,v in files.items():z.writestr('sd2snes/'+k,v)
            z.writestr('README-KO.txt',guide)
            z.writestr('manifest.json',json.dumps(dict(edition=1378,profile=mode,files=hashes),indent=2)+'\n')
        with ZipFile(new) as z:
            assert z.testzip() is None
            assert all('RESTORE' not in k.upper() and not k.lower().endswith(('.nes','.nsv','.srm')) for k in z.namelist())
            assert {k:sha(z.read('sd2snes/'+k)) for k in files}==hashes==json.loads(z.read('manifest.json'))['files']
        r['archives'][mode]=dict(zip=new.name,sha256=sha(new.read_bytes()),flash_sha256=sha(fw),images=27,
            image_bytes=sum(len(files[k]) for k in images),changed=changed)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1378.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])
if __name__=='__main__':package()
