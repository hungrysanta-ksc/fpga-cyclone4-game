# SPDX-License-Identifier: MIT
"""Bind the two 1478 ARM editions to 1477 release images and measured V47 diagnostics and replay evidence."""
from board_fps1471 import REPO
from arm_fps1478 import BASE,OUT
from package_fps1470 import inputs,timing,encode,decode,check_sram
from test_diag_fps1478 import check as test_logger
PRIOR=BASE.parent/'nes-window1477'
from package_fps1470 import read,archive,sha
from arm_review1468 import table
from zipfile import ZipFile
import json

GUIDE="""펌웨어와 보드 파일을 혼용하지 마세요. 1478 디버그판은 V47 수신 계측을 포함합니다.
기존 sd2snes 폴더와 저장 파일을 백업하고 한 판의 sd2snes 폴더 전체를 복사하세요.
닌자거북이 2 한글판의 슬롯 3을 불러오세요. 1·2회는 보트에서 이동과 공격, 3회는 무입력으로 측정하세요.
4회와 가능하면 5회는 슬롯 4에서 시작해 오른쪽으로 진행하며 공격하세요. 다른 슬롯에 덮어쓰지 마세요.
디버그판은 퀵로드 후 마지막 RUN부터 60초에 자동 종료됩니다. 회차별 nes-game-last, nes-progress, nes-frame, nes-stop을 함께 보관하세요.
배포판에서 물결과 고정 상태창의 경계, 피격 점멸, 적과 주인공의 겹침, L+R 메뉴와 퀵로드를 확인하세요."""


def build(trial):
    root=OUT/trial
    ids=read(root/'selectors.json')
    assert len(set(ids.values()))==42
    routes=read(root/'routes.json')
    assert set(routes.values())==set(ids.values()) and len(routes)==75 and all(ids[i]==k for i,k in routes.items())
    for k in ['v47','sh2u','vrc6','f7u']:assert read(root/(k+'-check.json'))['retail']['menu_released']
    suite=read(root/'release-checks.json')
    assert set(ids)==set(suite) and len({tuple(x) for x in suite.values()})==1
    fit=OUT/'v47/observer'
    current=inputs(fit/'inputs')
    original=inputs(BASE.parent/'nes-window1475/active/v47')
    assert current==inputs(OUT/'observer/v47') and current.keys()==original.keys()
    assert {n for n in original if current[n]!=original[n]}=={'nes_screen_status151.sv','nes_display1010.sv'}
    t=timing(fit)
    assert t['min_slack_ns']>=0 and t['STA_checks']==57
    check_sram('v26',fit,t)
    raw=(fit/'board.rbf').read_bytes()
    compressed=encode(raw)
    assert len(compressed)<=1048576 and decode(compressed)==raw
    t.update(image=sha(compressed),rbf=sha(raw),observer=sha((fit/'inputs/nes_display1010.sv').read_bytes()),
             status=sha((fit/'inputs/nes_screen_status151.sv').read_bytes()))
    assert 'observer # PASS SPI78' in (OUT/'observer.log').read_text()
    test_logger()
    owners=read(root/'release-owner.json')
    assert owners==read(root/'debug-owner.json') and set(owners)==set(ids) and len(set(owners.values()))==1
    full=read(root/'release-full.json')
    assert full==read(root/'debug-full.json') and set(full)==set(ids) and len(ids)==76
    assert all(v[1]==1562 for v in full.values()) and len({v[0] for v in full.values()})==1
    transition=read(root/'release-transition.json')
    assert set(transition)==set(ids) and len(set(transition.values()))==1
    assert transition==read(root/'debug-transition.json')

    swapped=read(root/'release-swap.json')
    assert swapped==read(root/'debug-swap.json') and set(swapped)==set(ids)
    assert len(set(swapped.values()))==1
    tests={}
    keys=['boat','next','attack','mix','jump18','jump50','idle803','pressure','pan46','pan52']
    strides=[f'stride-{step}-{i}' for step in (2,3,4) for i in range(step)]
    for key in keys+strides:
        pair=tests[key]={}
        for name in ('base',trial):
            d=read(OUT/f'{name}-{key}-release.json')
            if name==trial and key in keys:
                assert dict(d,thumb=0)==dict(read(OUT/f'{trial}-{key}-debug.json'),thumb=0)
            r=pair[name]={k:d[k] for k in ('frames','pixels_sha256','maps','seal','wire','warm_map_bytes','thumb')}
            if key in keys[4:8]:continue
            client=read(OUT/f'client-{key}-{name}.json')
            assert len(client)==d['frames'] and all(225<=b['scanline']<262 for b in client)
            if name=='base':base=[b['rgb'] for b in client]
            else:assert base==[b['rgb'] for b in client]
            r['scanlines']=[b['scanline'] for b in client]
            r['seal_ack']=[b['seal_ack'] for b in client]
            r['begin_ack']=[b['begin_ack'] for b in client]
            r['dma_bytes']=[sum(b['dma']) for b in client]
            if key not in strides:
                for field in ('fetch','poll','active','first_dma','after_dma'):
                    r[field]=[b[field] for b in client]
                assert all(b['fetch'] and b['fetch']<b['first_dma']<b['seal_ack'] and
                           b['active']+b['poll']+b['after_dma']<b['seal_ack'] for b in client)
        assert pair['base']['pixels_sha256']==pair[trial]['pixels_sha256']
        if key.startswith('pan'):
            assert pair['base']['maps'][2:4]==[int(key[-2:])*64]*2
            assert pair[trial]['maps'][2:4]==[128]*2
        if key in ('boat','next','pan46','pan52'):
            for k in ('begin_ack','seal_ack','dma_bytes','wire'):
                assert sum(pair[trial][k])<sum(pair['base'][k])
            assert pair[trial]['warm_map_bytes']<pair['base']['warm_map_bytes']
    variants={}
    for name in ('base','map','tail','dense',trial):
        vals=variants[name]={}
        for key in ('boat','next','pan46','pan52','mix','attack'):
            a=read(OUT/f'client-{key}-{name}.json')
            ref=read(OUT/f'client-{key}-base.json')
            assert [b['rgb'] for b in a]==[b['rgb'] for b in ref]
            d=read(OUT/f'{name}-{key}-release.json')
            assert d['pixels_sha256']==tests[key]['base']['pixels_sha256']
            vals[key]=dict(begin=sum(b['begin_ack'] for b in a),seal=sum(b['seal_ack'] for b in a),
                dma=sum(sum(b['dma']) for b in a),map_bytes=sum(d['maps']),wire=sum(d['wire']),obj=sum(d['obj']))
    objects={}
    for start in (240,420):
        obj=read(OUT/f'objects-{start}.json')
        assert obj['base']['trace']==obj[trial]['trace'] and obj['base']['tiles']>obj[trial]['tiles']
        objects[start]=obj
    report=dict(edition=1478,trial=trial,previous_images=1477,debug_v47=t,objects=objects,physical_1478=False,swap=next(iter(swapped.values())),
                selectors=ids,routes=routes,clock_hz=21477272,tests=tests,variants=variants,files={},
                transition=next(iter(transition.values())),owner_fixture=next(iter(owners.values())),
                legacy_fixtures=next(iter(suite.values())),full_map=next(iter(full.values())))
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    for mode in ('debug','release'):
        assert ids=={str(i):k for i,k in table(root/mode/'link/src').items() if k in set(ids.values())}
        assert suite==read(root/(mode+'-checks.json'))
        journal=read(root/(mode+'-save.json'))
        assert journal['strict_slots']==[1,2,3,4] and journal['renamed_pair'] and len(journal['states'])==7
        images={'nes-v47.bi3':compressed} if mode=='debug' else {}
        name,h=archive(mode,images,edition=1478,previous=PRIOR,debug_only_images=('nes-v47.bi3',),root=root,dest=dest,instructions=GUIDE,prior_images=42)
        with ZipFile(dest/name) as z,ZipFile(PRIOR/'handoff'/name.replace('1478','1477')) as old:
            assert z.testzip() is None and sha((dest/name).read_bytes())==h
            assert not any(n.lower().endswith(('.nes','.nsv','.srm')) for n in z.namelist())
            changed={f[8:] for f in z.namelist() if f.endswith('.bi3') and z.read(f)!=old.read(f)}
            assert changed==images.keys()
            assert all(z.read('sd2snes/'+k)==v for k,v in images.items())
            report['files'][name]=dict(sha256=h,firmware_bytes=len(z.read('sd2snes/firmware.stm')),journal=journal)
    (dest/'SHA256.txt').write_text(''.join(v['sha256']+'  '+n+'\n' for n,v in report['files'].items()))
    (REPO/'analysis/nes-fps1478.json').write_text(json.dumps(report,indent=2)+'\n',newline='\n')


if __name__=='__main__':build('final')
