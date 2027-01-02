# SPDX-License-Identifier: MIT
"""Ship only images matching signed-off inputs, active selectors and clean collateral."""
from board_fps1471 import REPO
from board_fps1473 import BASE,OUT
from package_fps1470 import read, archive, sha, inputs, timing, encode, decode, check_sram
from zipfile import ZipFile
from arm_review1468 import table
import json,re,sys

GUIDE="""기존 sd2snes 폴더와 세이브를 백업한 뒤 한 판본의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요.
배트맨 일본판 슬롯 1에서 오른쪽으로 걸어가서 피격 직후 색상 전환과 뒤이은 점멸이 보이는지 확인하세요. 무입력으로도 한 차례 피격됩니다.
악마성 전설은 계단 위쪽에서 우측으로 이동해 박쥐 피격과 점멸을 확인하세요.
닌자거북이 2는 보트 장면 슬롯 2를 로드한 다음 움직이지 말고 기다리세요. 물결과 화면 위아래 경계에 잔상이 없는지 확인하세요.
파이어 엠블렘 두 판본은 지난번처럼 초반 맵과 전투까지 진행하세요. 연사 동작은 그대로입니다.
디버그판에서는 각 실행의 nes-game-last, nes-progress, nes-frame, nes-stop 파일을 함께 보관하세요.
배포판의 L+R 메뉴와 퀵세이브, 퀵로드도 확인하세요. 이상이 있으면 백업한 폴더 전체를 복원하세요."""

TARGETS={'f7u':('shared','fit2','fit2'),'vrc6':('address','fit7','fit')}


def inherited(k):
    from pad_fps1472 import source
    if k=='cool':return BASE.parent/'nes-window1466/cool/fit4/inputs'
    if k in read(REPO/'analysis/nes-fps1472.json')['fit']:
        return BASE/k/('fit3' if k=='bnd' else 'fit2' if k=='f7u' else 'fit')/'inputs'
    return source(k)


def audit():
    from prepare_cart1467 import read as receiver
    ids=read(OUT/'trial/selectors.json')
    summary={}
    with ZipFile(BASE/'handoff/NES-1472-RELEASE-SD-ROOT.zip') as z:
        for k in sorted(set(ids.values())):
            p=inherited(k)
            image=z.read('sd2snes/nes-'+k+'.bi3')
            assert decode(image)==(p.parent/'board.rbf').read_bytes(),k
            top=(p/'nes_live_joint.sv').read_text()
            summary[k]=dict(guard='admit1425' in top,client=sha(receiver(p)),image=sha(image))
    assert [k for k,v in summary.items() if v['guard']]==['jh','vrc6']
    (OUT/'audit.json').write_text(json.dumps(summary,indent=2))
    print('1472 images',len(summary),'clients',len(set(v['client'] for v in summary.values())))


def verify(k):
    folder,target,baseline=TARGETS[k]
    fit=OUT/k/target
    src=OUT/folder/k
    before=BASE/k/baseline/'inputs'
    expected={'nes_live_joint.sv','nes_capture_lease201.sv'}
    if k=='vrc6':
        expected.update(['nes_run_observer134.sv','nes_screen_status151.sv','board.sdc',
                         'cdc576.sdc','initial576.sdc','fitter-guidance.sdc','fxpak_nes_screen137_top.sv'])
        # The implementation must use exactly the logic tested by the
        # snapshot comparison. Only tighten the PSRAM address budget.
        tested=inputs(OUT/'monitor'/k)
        actual=inputs(src)
        assert tested.keys()==actual.keys()
        assert {n for n in tested if tested[n]!=actual[n]}=={'board.sdc'}
        assert (src/'board.sdc').read_bytes()==(OUT/'monitor'/k/'board.sdc').read_bytes()+(
            b'\nset_max_delay 18.0 -from [all_registers] -to [get_ports {ROM_ADDR*}]\n')
    for n in ('nes_live_joint.sv','nes_capture_lease201.sv'):
        assert (src/n).read_bytes()==(OUT/'shared'/k/n).read_bytes()
    original,final=inputs(before),inputs(src)
    assert final==inputs(fit/'inputs') and original.keys()==final.keys()
    assert {n for n in final if final[n]!=original[n]}==expected
    with ZipFile(BASE/'handoff/NES-1472-RELEASE-SD-ROOT.zip') as z:
        prior=z.read('sd2snes/nes-'+k+'.bi3')
        assert decode(prior)==(before.parent/'board.rbf').read_bytes()
        previous=sha(prior)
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
    assert len(set(ids.values()))==42
    routes=read(root/'routes.json')
    assert set(routes.values())==set(ids.values()) and len(routes)==75 and all(ids[i]==k for i,k in routes.items())
    for k in ['v47','sh2u','vrc6','f7u']:assert read(root/(k+'-check.json'))['retail']['menu_released']
    suite=read(root/'release-checks.json')
    assert set(ids)==set(suite) and len({tuple(x) for x in suite.values()})==1
    guards={}
    phases={}
    for k,inputs_ in [('f7u',['right','still']),('vrc6',['left8','still'])]:
        guards[k]=passed('lease-'+k,'PASS lease')
        for scene in inputs_:
            name=k+'-'+scene
            passed('phase-'+name,'PASS '+k.upper()+' OAM')
            phases[name]=read(OUT/(name+'.json'))
            assert len(phases[name])==10
    guards['snapshot']=passed('monitor-vrc6','PASS snapshot')
    for k in ('right','still'):
        scene=OUT/'bat' if k=='right' else OUT/'bat/still'
        phases['model-'+k]=[v for v in read(scene/'model.json')['schedules']
                            if v['stride']==2 and v['threshold'] in (None,2)]
        checked=[v for v in phases['model-'+k] if v['threshold']==2]
        assert sorted(v['offset'] for v in checked)==[0,1]
        for v in checked:
            visible,total=v['shown'],v['total']
            assert len(visible)==len(total)==(7 if k=='right' else 1)
            assert all(0<n<t for n,t in zip(visible,total)) and v['longest_hidden']<=4
            rtl=next(row for row in phases['f7u-'+k] if row[:2]==[2,v['offset']])
            assert rtl[2:6]==[v['accepted'],len(v['skips']),sum(visible),sum(total)-sum(visible)]
            assert rtl[6]<=4
    assert all(row[3]==0 for row in phases['vrc6-still'])
    assert all(row[6]<=4 for row in phases['vrc6-left8'])
    samples=[read(OUT/'mixed'/(i+'.json')) for i in ids]
    assert [v['image'] for v in samples]==list(ids.values())
    assert len({v['output'] for v in samples})==1 and all(v['lengths']==[1754] for v in samples)
    report=dict(edition=1473,measured=read(OUT/'measured.json'),physical_1473=False,selectors=ids,
                controls=guards,phases=phases,routes=routes,fit={},files={},mixed=dict(
                tested=len(samples),pixels_sha256=samples[0]['output'],guard=read(OUT/'mixed/142-guard.json')),
                checks={k:read(root/(k+'.json')) for k in ('ordinary','dense','motion','fire','split','col0','idle')})
    report['prior_images']=read(OUT/'audit.json')
    assert set(report['prior_images'])==set(ids.values())
    motion=report['checks']['motion']
    assert motion['after']['pixels_sha256']==motion['display']['pixels_sha256']
    assert motion['after']['section5_lengths']==[3418,1754,1754,1754]
    assert motion['display']['section5_lengths']==[3418,1754,3418,3418]
    images={}
    for k in TARGETS:
        t,data=verify(k)
        images['nes-'+k+'.bi3']=data
        report['fit'][k]=t
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    for mode in ('debug','release'):
        assert ids=={str(i):k for i,k in table(root/mode/'link/src').items() if k in set(ids.values())}
        assert suite==read(root/(mode+'-checks.json'))
        journal=read(root/(mode+'-save.json'))
        assert journal['strict_slots']==[1,2,3,4] and journal['renamed_pair'] and len(journal['states'])==5
        name,h=archive(mode,images,edition=1473,previous=BASE,root=root,dest=dest,instructions=GUIDE,prior_images=42)
        with ZipFile(dest/name) as z,ZipFile(BASE/'handoff'/name.replace('1473','1472')) as old:
            assert z.testzip() is None and sha((dest/name).read_bytes())==h
            assert not any(n.lower().endswith(('.nes','.nsv','.srm')) for n in z.namelist())
            changed={f[8:] for f in z.namelist() if f.endswith('.bi3') and z.read(f)!=old.read(f)}
            assert changed==images.keys()
            assert all(z.read('sd2snes/'+k)==v for k,v in images.items())
            report['files'][name]=dict(sha256=h,firmware_bytes=len(z.read('sd2snes/firmware.stm')),journal=journal)
    (dest/'SHA256.txt').write_text(''.join(v['sha256']+'  '+n+'\n' for n,v in report['files'].items()))
    (REPO/'analysis/nes-fps1473.json').write_text(json.dumps(report,indent=2)+'\n',newline='\n')


if __name__=='__main__':
    if sys.argv[1]=='audit':audit()
    elif sys.argv[1]=='trial':build(sys.argv[1])
    else:
        for k in sys.argv[1:]:print(k,verify(k)[0]['min_slack_ns'],flush=True)
