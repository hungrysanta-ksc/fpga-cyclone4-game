# SPDX-License-Identifier: MIT
MN4='readyFit'
from board_fps1471 import REPO
from arm_fps1479 import BASE,OUT
from package_fps1470 import inputs,timing,encode,decode,check_sram
from board_fps1479 import inherited,K
PRIOR=BASE
from package_fps1470 import read,archive,sha
from arm_review1468 import table
from zipfile import ZipFile
import json

GUIDE='''1479 펌웨어와 MN4, M36 보드를 같은 판으로 설치하세요. 기존 sd2snes와 저장 파일은 별도 백업하세요.
1, 2회는 The Manhattan Project (USA) 슬롯 1, 3, 4회는 Turtle Power Edition (U) 슬롯 1에서 시작하세요.
각각 첫 회는 무입력, 두 번째는 오른쪽 이동과 공격으로 진행하세요. 5회는 한글판 슬롯 3에서 이동과 공격으로 비교하세요.
디버그판은 마지막 퀵로드 후 60초에 종료됩니다. 각 회차의 nes-game-last, nes-progress, nes-frame, nes-stop을 함께 보관하세요.
배포판은 시간 제한이 없습니다. 물결과 상태창 경계, 적과 주인공의 겹침, 피격 점멸과 L+R 메뉴 복귀도 확인하세요.'''


def build(trial):
    root=OUT/trial
    ids=read(root/'selectors.json')
    assert len(set(ids.values()))==42
    routes=read(root/'routes.json')
    assert set(routes.values())==set(ids.values()) and len(routes)==75 and all(ids[i]==k for i,k in routes.items())
    for k in ['mn4','m36','v47','sh2u','vrc6','f7u']:assert read(root/(k+'-check.json'))['retail']['menu_released']
    suite=read(root/'release-checks.json')
    assert set(ids)==set(suite) and len({tuple(x) for x in suite.values()})==1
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
    images={}
    boards={}
    for k in K:
        target='fit' if k=='m36' else MN4
        src='shared' if target=='fit' else 'ready'
        fit=OUT/k/target
        current=inputs(fit/'inputs')
        original=inputs(inherited(k))
        assert current==inputs(OUT/src/k) and current.keys()==original.keys()
        changed={n for n in current if current[n]!=original[n]}
        expected={'nes_native_frame201.sv','nes_native_compact181.sv','nes_native_raster181.sv','nes_capture_lease201.sv'}
        if src=='ready':expected.update(['nes_rom_loader.sv','nes_rom_spi.sv','nes_run_observer134.sv','nes_screen_status151.sv'])
        assert changed==expected,changed
        t=timing(fit)
        assert t['min_slack_ns']>=0 and t['STA_checks']==57
        check_sram('v26',fit,t)
        raw=(fit/'board.rbf').read_bytes()
        name='nes-'+k+'.bi3'
        images[name]=encode(raw)
        with ZipFile(BASE/'handoff/NES-1478-RELEASE-SD-ROOT.zip') as z:
            assert decode(z.read('sd2snes/'+name))==(inherited(k).parent/'board.rbf').read_bytes()
        assert decode(images[name])==raw and len(images[name])<=1048576
        portable=read(OUT/('portable-'+k+'.json'))
        assert set(portable)=={i for i,board in ids.items() if board==k}
        boards[k]=dict(timing=t,changed=sorted(changed),image=sha(images[name]),portable=portable)
        paired={}
        for v in ['old','shared']:
            rows=read(OUT/(v+'-'+k)/'compare.json')
            assert len(rows)==10
            indices=[j for j,r in enumerate(rows) if r['valid']=='1']
            assert all(r['rows']=='224' and r['owned']=='1' for r in rows)
            if indices:
                frame=read(OUT/(v+'-'+k+'.json'))
                assert next(iter(frame.values()))['frames']==len(indices)
            else:frame={}
            paired[v]=dict(indices=indices,rows=rows,arm=frame)
        assert paired['old']['indices']==([4,5,6] if k=='mn4' else [2,3])
        assert paired['shared']['indices']==list(range(10))
        assert all(int(r['errors'],16)==0 and int(r['patcherr'],16)==0 for r in paired['shared']['rows'])
        old=read(OUT/f'client-{k}-old.json')
        new=read(OUT/f'client-{k}-shared.json')
        assert len(old)==len(paired['old']['indices']) and len(new)==len(paired['shared']['indices'])
        for j,idx in enumerate(paired['old']['indices']):
            assert old[j]['rgb']==new[paired['shared']['indices'].index(idx)]['rgb']
        paired['shared']['scanlines']=[r['scanline'] for r in new]
        boards[k]['slot1']=paired
    assert '# PASS streams=' in (OUT/'compare-vsim.log').read_text(errors='replace')
    assert '# PASS READY' in (OUT/'ready-vsim.log').read_text(errors='replace')
    runs=read(OUT/'physical1478.json')
    large=[m for r in runs[3:] for m in r['largest_maps'] if m['frame']>2 and m['rows']>=46]
    from statistics import median
    assert all(m['receiver']['valid'] for r in runs for m in r['largest_maps'])
    large_stats=dict(samples=len(large),destination_history=sum(m['stale_only']>m['dirty'] for m in large),
                     median_post_ms=median(m['post_ms'] for m in large),
                     nominal_payload_ms=median(m['receiver']['dma_payload_ms'] for m in large),
                     poll_estimate_ms=median(m['receiver']['poll_estimate_ms'] for m in large))
    report=dict(edition=1479,large_stats=large_stats,boards=boards,selectors=ids,routes=routes,files={},
                physical1478=[{k:v for k,v in r.items() if k not in ('largest_maps','peaks')} for r in runs],
                legacy=next(iter(suite.values())),transition=next(iter(transition.values())),
                owner=next(iter(owners.values())),full=next(iter(full.values())),swap=next(iter(swapped.values())))
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    for mode in ('debug','release'):
        assert ids=={str(i):k for i,k in table(root/mode/'link/src').items() if k in set(ids.values())}
        assert suite==read(root/(mode+'-checks.json'))
        journal=read(root/(mode+'-save.json'))
        assert journal['strict_slots']==[1,2,3,4] and journal['renamed_pair'] and len(journal['states'])==11
        name,h=archive(mode,images,edition=1479,previous=PRIOR,debug_only_images=('nes-v47.bi3',),root=root,dest=dest,instructions=GUIDE,prior_images=42)
        with ZipFile(dest/name) as z,ZipFile(PRIOR/'handoff'/name.replace('1479','1478')) as old:
            assert z.testzip() is None and sha((dest/name).read_bytes())==h
            assert not any(n.lower().endswith(('.nes','.nsv','.srm')) for n in z.namelist())
            changed={f[8:] for f in z.namelist() if f.endswith('.bi3') and z.read(f)!=old.read(f)}
            assert changed==images.keys()
            assert all(z.read('sd2snes/'+k)==v for k,v in images.items())
            report['files'][name]=dict(sha256=h,firmware_bytes=len(z.read('sd2snes/firmware.stm')),journal=journal)
    (dest/'SHA256.txt').write_text(''.join(v['sha256']+'  '+n+'\n' for n,v in report['files'].items()))
    (REPO/'analysis/nes-fps1479.json').write_text(json.dumps(report,indent=2)+'\n',newline='\n')


if __name__=='__main__':build('final')
