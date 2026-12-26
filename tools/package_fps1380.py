# SPDX-License-Identifier: MIT
"""Gate the 1380 shared map and input policies and both SD archives on the selected board and linked ARM checks."""
from zipfile import ZipFile,ZIP_DEFLATED
from arm_fps1380 import OUT,BASE,LAST as OLD,NAME,REPO,RTL
from check_fps1368 import sha,prior
from decode_cart1155 import decode
import json,sys,statistics

def package():
    arm=OUT/sys.argv[1]
    root=RTL
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/'docs/nes-fps1380.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    previous=json.loads((REPO/'analysis/nes-fps1379.json').read_bytes())
    hw=json.loads((REPO/'analysis/nes-hardware1379.json').read_bytes())['hardware1379']
    r=dict(edition=1380,archives={},hardware1379=hw,hardware1380=None,
           build=dict(arm=arm.name,board='1379/'+root.name,baseline=1379),
           scope='ARM links with pin replay, modeled SPI credits and Mesen 65816 callbacks. No physical FPS claim.')
    for k in ('checks','timer','fat','loan','banks','pixels-debug','pixels-release','cross','equal'):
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
    # Each condition has one modeled previous receipt and one capture offer.
    r['timing']={}
    r['summary']={}
    for name in dict.fromkeys(('four','one','single','batch','fit','literal','packed','copy','palette',arm.name)):
        group=r['timing'][name]={}
        for mode in ('debug','release') if name in ('four','literal','packed','copy','palette',arm.name) else ('debug',):
            table=group[mode]={}
            for end in (1470,-1470,2910,2970,-2970,3000):
                for delay in (0,8000,10000,14000):
                    key=f'{mode}-{end}-16000-{delay}'
                    q=json.loads((OUT/name/'timed'/key/'result.json').read_bytes())
                    table[key]=q
                    if name in ('one','single','batch'):
                        assert q['output']==r['timing']['four'][mode][key]['output']
            for window,rows in [('all',list(table.values())),('20-25',[x for k,x in table.items() if '1470' in k]),
                                ('45-50',[x for k,x in table.items() if '1470' not in k])]:
                v=[x['intervals']['0'] for x in rows]
                row={k:round(statistics.mean(x[k] for x in rows),2) for k in ('ea','d2','seal','poll')}
                row.update(ack_ms=round(statistics.mean(x['ack_interval_ms'] for x in v),4),
                           vb=[sum(x['vb']==i for x in v) for i in range(1,5)],
                           line=max(x['line'] for x in v))
                assert sum(row['vb'])==len(v)
                r['summary'][name+'-'+mode+'-'+window]=row
    finish(r,arm,root,out,guide,previous,OUT,OLD)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1380.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])
def finish(r,arm,root,out,guide,previous,captures,old,*,prior_board=None,unchanged_release=False):
    edition=r['edition']
    checks=r['checks']
    assert len(r['equal'])==6
    for case in r['equal'].values():
        assert case[arm.name+'debug']==case[arm.name+'release']
        for a,b in zip(case['base'],case[arm.name+'debug'],strict=True):assert a['digest']==b['digest']
    r['input_blocks']={k:len(v) for trial in ('bus2','bus3') for k,v in json.loads((captures/trial/'d1.json').read_bytes()).items()}
    assert len(r['input_blocks'])==14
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
        path=old/'handoff'/info['zip']
        assert sha(path.read_bytes())==info['sha256']
        with ZipFile(path) as z:
            before=json.loads(z.read('manifest.json'))['files']
            files={k:z.read('sd2snes/'+k) for k in before}
        assert {k:sha(v) for k,v in files.items()}==before
        expected=[] if unchanged_release and mode=='release' else ['firmware.stm']
        if prior_board is not None:
            assert files[NAME]==(prior_board/NAME).read_bytes()
            files[NAME]=(root/NAME).read_bytes()
            assert sha(files[NAME])==r['verified']['image_sha256']
            expected.append(NAME)
        assert files[NAME]==(root/NAME).read_bytes()
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        assert sha(fw)==checks[mode]['sha256'] and len(fw)<=212992
        assert (f'debug{edition}'.encode() in fw)==(mode=='debug') and f'debug{edition-1}'.encode() not in fw
        files['firmware.stm']=fw
        hashes={k:sha(v) for k,v in files.items()}
        changed=sorted(k for k,v in hashes.items() if before[k]!=v)
        assert changed==sorted(expected)
        images={k for k in files if k.startswith('nes-') and k.endswith('.bi3')}
        assert len(images)==27 and images==set(prior['installed_images'])
        new=out/info['zip'].replace(str(edition-1),str(edition))
        with ZipFile(new,'w',ZIP_DEFLATED) as z:
            for k,v in files.items():z.writestr('sd2snes/'+k,v)
            z.writestr('README-KO.txt',guide)
            z.writestr('manifest.json',json.dumps(dict(edition=edition,profile=mode,files=hashes),indent=2)+'\n')
        with ZipFile(new) as z:
            assert z.testzip() is None
            assert all('RESTORE' not in k.upper() and not k.lower().endswith(('.nes','.nsv','.srm')) for k in z.namelist())
            assert {k:sha(z.read('sd2snes/'+k)) for k in files}==hashes==json.loads(z.read('manifest.json'))['files']
        r['archives'][mode]=dict(zip=new.name,sha256=sha(new.read_bytes()),flash_sha256=sha(fw),images=27,
            image_bytes=sum(len(files[k]) for k in images),changed=changed)

if __name__=='__main__':package()
