# SPDX-License-Identifier: MIT
"""Ship only images matching signed-off inputs, active selectors and clean collateral."""
from board_fps1471 import OUT,BASE,REVIEW,REMAIN,REPO
from package_fps1470 import read, archive, sha, inputs, timing, encode, decode, check_sram
from zipfile import ZipFile
from arm_review1468 import table
import json,re,sys

GUIDE="""세이브와 1470을 백업한 뒤 선택한 판본의 sd2snes 폴더 전체를 덮어쓰세요.
악마성 전설 한글판은 슬롯 1에서 계단을 올라 오른쪽으로 조금 이동하세요.
박쥐에 맞은 뒤 캐릭터가 계속 사라지지 않고 깜박이는지 두세 번 확인하세요.
파이어 엠블렘 v1.4는 1469와 같은 동선으로 처음부터 맵 스크롤과 전투까지 진행하세요.
디버그판은 60초 자동 종료 후 nes-game-last, nes-progress, nes-frame, nes-stop 네 파일을 보관하세요.
다른 게임은 화면 전환, 대화창 테두리, 퀵세이브와 로드를 확인하세요.
이상이 있으면 1470의 sd2snes 폴더 전체를 복원하세요."""

CHANGES={'sh2u':('timed','retimed',{'rtl/nes.v','nes_native_arbiter165.sv','nes_rom_service.sv','nes_rom_spi.sv'}),
         'vrc6':('hit','hitfit',{'nes_live_joint.sv','nes_source_epoch207.sv'})}


def verify(k):
    folder,target,expected=CHANGES.get(k,('active','fit',{'nes_rom_spi.sv'} if k=='gim' else set()))
    fit=OUT/k/target
    src=OUT/folder/k
    before=BASE/('sh2u/fit/inputs' if k=='sh2u' else 'select2/vrc6') if k in CHANGES else REVIEW/k/'board'
    original,final=inputs(before),inputs(src)
    assert final==inputs(fit/'inputs') and original.keys()==final.keys()
    assert {n for n in final if final[n]!=original[n]}==expected
    if k in REMAIN:
        prior=read(REVIEW/'review.json')[k]
        assert all(original[n]==h for n,h in prior['inputs'].items())
        previous=prior['old_image']
    else:
        previous=read(REPO/'analysis/nes-fps1470.json')['fit'][k]['image']
    name='nes-'+k+'.bi3'
    with ZipFile(BASE/'handoff/NES-1470-RELEASE-SD-ROOT.zip') as z:
        assert sha(z.read('sd2snes/'+name))==previous
    t=timing(fit)
    assert t['min_slack_ns']>=0 and t['STA_checks']==57
    if len((fit/'sram.tsv').read_text().splitlines())>1:
        check_sram(k,fit,t)
    else:
        live=(fit/'inputs/nes_live_joint.sv').read_text()
        check_sram('mxr' if re.search(r'assign\s+sram_drive\s*=\s*0;',live) else 'v26',fit,t)
    raw=(fit/'board.rbf').read_bytes()
    compressed=encode(raw)
    assert len(compressed)<=1048576 and decode(compressed)==raw
    t.update(previous=previous,image=sha(compressed),rbf=sha(raw))
    return t,compressed


def passed(log,pattern):
    text=(OUT/(log+'-vsim.log')).read_text(errors='replace')
    assert '# Errors: 0,' in text and '** Fatal' not in text,log
    return next(line.strip('# ') for line in text.splitlines() if pattern in line)


def build(trial):
    root=OUT/trial
    ids=read(root/'selectors.json')
    keys=set(ids.values())&set(REMAIN)
    assert len(set(ids.values()))==34+len(keys)
    routes=read(root/'routes.json')
    assert set(routes.values())==keys|{'sh2u','vrc6','v47'} and all(ids[i]==k for i,k in routes.items())
    for k in ['v47','sh2u','vrc6']:assert read(root/(k+'-check.json'))['retail']['menu_released']
    suite=read(root/'release-checks.json')
    assert set(ids)==set(suite) and len({tuple(x) for x in suite.values()})==1
    controls={k:passed(k,'PASS '+word) for k,word in [
        ('epoch-vrc6','epoch'),('boot-sh2u','boot'),('phase-left8','VRC6'),('phase-still','VRC6')]}
    if 'gim' in keys:controls['gim']=passed('select-gim','select')
    service={}
    for f in ['2220','450']:
        assert (OUT/f/'results.json').exists()
        s=read(OUT/f/'results.json')
        for phase in ['new1','new2']:
            assert s[phase]['samples']>76000 and s[phase]['max_latency']<=7
            assert s[phase]['visible']>0 and s[phase]['replies']>s['prior']['replies']
        service[f]=s
    report=dict(edition=1471,measured=read(OUT/'measured.json'),physical_1471=False,selectors=ids,
                service=service,controls=controls,routes=routes,phase=read(OUT/'phase.json'),fit={},files={})
    images={}
    for k in sorted(keys|set(CHANGES)):
        t,data=verify(k)
        if k in keys:
            passed('replay-1338-'+k,'PASS replay')
            pins=read(root/(k+'-pins.json'))
            assert pins['pixels']==next(iter(suite.values()))[0] and pins['certificates']
            t['collector']=pins
            if k=='bnd':
                variant=read(root/'band159-pins.json')
                assert variant['pixels']==pins['pixels'] and variant['certificates']==pins['certificates']
                assert pins['selector']==170 and variant['selector']==169
                t['mapper159']=variant
        images['nes-'+k+'.bi3']=data
        report['fit'][k]=t
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    for mode in ('debug','release'):
        assert ids=={str(i):k for i,k in table(root/mode/'link/src').items() if k in set(ids.values())}
        assert suite==read(root/(mode+'-checks.json'))
        journal=read(root/(mode+'-save.json'))
        assert journal['strict_slots']==[1,2,3,4] and journal['renamed_pair'] and len(journal['states'])==4
        name,h=archive(mode,images,edition=1471,previous=BASE,root=root,dest=dest,instructions=GUIDE,prior_images=42)
        with ZipFile(dest/name) as z,ZipFile(BASE/'handoff'/name.replace('1471','1470')) as old:
            assert z.testzip() is None and sha((dest/name).read_bytes())==h
            assert not any(n.lower().endswith(('.nes','.nsv','.srm')) for n in z.namelist())
            changed={f[8:] for f in z.namelist() if f.endswith('.bi3') and z.read(f)!=old.read(f)}
            assert changed==images.keys()
            assert all(z.read('sd2snes/'+k)==v for k,v in images.items())
            report['files'][name]=dict(sha256=h,firmware_bytes=len(z.read('sd2snes/firmware.stm')),journal=journal)
    (dest/'SHA256.txt').write_text(''.join(v['sha256']+'  '+n+'\n' for n,v in report['files'].items()))
    (REPO/'analysis/nes-fps1471.json').write_text(json.dumps(report,indent=2)+'\n',newline='\n')


if __name__=='__main__':
    if sys.argv[1] in ('trial','final'):build(sys.argv[1])
    else:
        for k in sys.argv[1:]:print(k,verify(k)[0]['min_slack_ns'],flush=True)
