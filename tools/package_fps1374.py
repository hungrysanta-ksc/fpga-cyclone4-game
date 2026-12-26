# SPDX-License-Identifier: MIT
"""Release only the validated ARM links with the unchanged 1373 bitstreams."""
from zipfile import ZipFile,ZIP_DEFLATED
from prepare_fps1374 import OUT,BASE,OLD,NAME,REPO
from check_fps1368 import sha,prior
from decode_cart1155 import decode
import json

def package():
    arm=OUT/'arm12'
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/'docs/nes-fps1374.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    previous=json.loads((REPO/'analysis/nes-fps1373.json').read_bytes())
    hw=json.loads((REPO/'analysis/nes-hardware1373.json').read_bytes())['hardware1373']
    r=dict(edition=1374,archives={},hardware1373=hw,hardware1374=None,
           build=dict(arm=arm.name,board='1373 fit01',baseline=1373),
           scope='Same captured inputs. SPI timing, credit and ROM grants modeled, tile aperture fixture for 65816. Physical FPS pending.')
    for k in ('checks','timer','fat','loan','banks','pixels-debug','pixels-release','cross','paced','clock','driver','combined'):
        r[k]=json.loads((arm/(k+'.json')).read_bytes())
    probes=decode((arm/'synthetic.bin').read_bytes(),board=160)['peaks']
    for q in probes:
        assert q['input_probe']['fpga_ticks']['capture_to_offer']==40+q['frame']
    r['injected_stamps']=probes
    for mode in ('debug','release'):
        a,b=[r['clock'][mode+'_'+key] for key in ('before','after')]
        assert b['poll']['mean_phase_wait_us']<a['poll']['mean_phase_wait_us']
        for key in ('wide1','wide2'):
            assert b[key]['rom']==a[key]['rom']==160
            assert b[key]['seal_ms']<a[key]['seal_ms']
    assert len(r['combined'])==2
    for pair in r['combined'].values():
        assert all(len(t['delays'])==4 for t in pair.values())
    for label in ('late','entry','exit','moving'):
        for delay in (0,4000,8000,12000):
            row=r['paced'][label+str(delay)]
            a,b=row['before'],row['after']
            assert b['dma_starts']<a['dma_starts'] and b['bus']['begin_to_seal_us']<a['bus']['begin_to_seal_us']
    assert r['pixels-debug']==r['pixels-release'] and len(r['pixels-debug'])==9
    assert all(v['reconstructed_pixels']==57344 and v['reconstructed_mismatches']==0 for v in r['pixels-debug'].values())
    assert len(r['paced'])==20 and len(r['banks'])==5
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
        assert files[NAME]==(OLD/'fit01'/NAME).read_bytes()
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        assert sha(fw)==checks[mode]['sha256'] and len(fw)<=212992
        files['firmware.stm']=fw
        hashes={k:sha(v) for k,v in files.items()}
        changed=sorted(k for k,v in hashes.items() if before[k]!=v)
        assert changed==['firmware.stm']
        images={k for k in files if k.startswith('nes-') and k.endswith('.bi3')}
        assert len(images)==27 and images==set(prior['installed_images'])
        new=out/info['zip'].replace('1373','1374')
        with ZipFile(new,'w',ZIP_DEFLATED) as z:
            for k,v in files.items():z.writestr('sd2snes/'+k,v)
            z.writestr('README-KO.txt',guide)
            z.writestr('manifest.json',json.dumps(dict(edition=1374,profile=mode,files=hashes),indent=2)+'\n')
        with ZipFile(new) as z:
            assert z.testzip() is None
            assert all('RESTORE' not in k.upper() and not k.lower().endswith(('.nes','.nsv','.srm')) for k in z.namelist())
            assert {k:sha(z.read('sd2snes/'+k)) for k in files}==hashes==json.loads(z.read('manifest.json'))['files']
        r['archives'][mode]=dict(zip=new.name,sha256=sha(new.read_bytes()),flash_sha256=sha(fw),images=27,
            image_bytes=sum(len(files[k]) for k in images),changed=changed)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1374.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])
if __name__=='__main__':package()
