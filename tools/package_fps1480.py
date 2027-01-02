# SPDX-License-Identifier: MIT
from board_fps1471 import REPO
from arm_fps1480 import BASE,OUT
from package_fps1470 import inputs,timing,encode,decode,check_sram
from rtl_fps1480 import original
PRIOR=BASE
from package_fps1470 import read,archive,sha
from arm_review1468 import table
from zipfile import ZipFile
import json

GUIDE='''1480 펌웨어와 CS1, MN4, M36, V47 보드를 같은 판으로 설치하세요. 기존 sd2snes와 저장 파일은 별도 백업하세요.
1, 2회는 The Manhattan Project (USA) 슬롯 1, 3, 4회는 Turtle Power Edition (U) 슬롯 1에서 시작하세요.
각각 첫 회는 무입력, 두 번째는 오른쪽 이동과 공격으로 진행하세요. 5회는 한글판 슬롯 3에서 이동과 공격으로 비교하세요.
디버그판은 마지막 퀵로드 후 60초에 종료됩니다. 각 회차의 nes-game-last, nes-progress, nes-frame, nes-stop을 함께 보관하세요.
배포판은 시간 제한이 없습니다. 물결과 상태창 경계, 적과 주인공의 겹침, 피격 점멸과 L+R 메뉴 복귀도 확인하세요.
Thunder & Lightning (U)는 시작 후 패들 이동과 공 발사, 벽돌 충돌을 보고 빈 슬롯에 저장한 뒤 불러오세요.'''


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
    boards={}
    modes={'debug':{},'release':{}}
    for k,folder,source in [('cs1','fit','active'),('v47','fit','active'),('v47','debugFit','debug'),('mn4','debugFit','debug'),('m36','debugFit','debug')]:
        fit=OUT/k/folder
        assert inputs(fit/'inputs')==inputs(OUT/source/k)
        t=timing(fit)
        assert t['min_slack_ns']>=0 and t['STA_checks']==57
        check_sram('v26',fit,t)
        raw=(fit/'board.rbf').read_bytes()
        name='nes-'+k+'.bi3'
        payload=encode(raw)
        assert decode(payload)==raw and len(payload)<=1048576
        boards[k+'-'+folder]=dict(timing=t,image=sha(payload))
        modes['debug' if source=='debug' else 'release'][name]=payload
        if k=='cs1':modes['debug'][name]=payload
    gx=read(root/'thunder-check.json')
    assert gx['retail']['menu_released'] and gx['retail']['stage_blocks']==320
    passed=next(l for l in (OUT/'gx/thunder-vsim.log').read_text(errors='ignore').splitlines() if '# PASS SAVE STOP cold LOAD' in l)
    summary={}
    for k in ['mn4','m36','pressure','attack','jump18','jump50','boat','next']:
        row=summary[k]={}
        for variant in ('old',trial):
            data=read(OUT/f'{variant}-{k}-release.json')
            if variant==trial:
                assert dict(data,thumb=0)==dict(read(OUT/f'{variant}-{k}-debug.json'),thumb=0)
                assert data['visible']==row['old']['visible']
            entry=row[variant]=dict(frames=data['frames'],wire=sum(data['wire']),warm_map=data['warm_map_bytes'],
                rows=[a[4] for a in data['trace']],seal=sum(data['seal']),visible=data['visible'],
                bg=sum(t['bg_tiles'] for t in data['tiles']),obj=sum(t['obj_tiles'] for t in data['tiles']))
            if k in ('mn4','m36'):
                a=read(OUT/f'client-{k}-{variant}.json')
                assert len(a)==10
                entry['client']={n:sum(x[n] for x in a) for n in ('begin_ack','seal_ack','poll','after_dma','active')}
                entry['client']['dma']=sum(sum(x['dma']) for x in a)
                rgb=[x['rgb'] for x in a]
                if variant=='old':ref=rgb
                else:assert rgb==ref
            else:
                cap=read((original(k) if variant=='old' else OUT/('surf-'+k))/'compare.json')
                entry['raw']=[int(x.get('new',x)['raw']) for x in cap]
                assert len(cap)==data['frames']
        if k in ('mn4','m36','pressure'):
            row['synthetic']=read(root/('banks-'+k+'.json'))
    limits={k:read(OUT/(k+'-pressure')/'compare.json')[0] for k in ('inject1479','inject1480','injectOverflow')}
    assert [(x['valid'],x['raw'],x['patcherr']) for x in limits.values()]==[('0','7','08'),('1','6','00'),('0','7','08')]
    for mode in ['release','debug']:
        assert read(OUT/f'{trial}-injected-{mode}.json')['visible']==summary['pressure']['old']['visible']
    report=dict(edition=1480,limits=limits,boards=boards,selectors=ids,routes=routes,files={},gx=gx,rtl=passed,replay=summary,
                legacy=next(iter(suite.values())),transition=next(iter(transition.values())),
                owner=next(iter(owners.values())),full=next(iter(full.values())),swap=next(iter(swapped.values())))
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    for mode in ('debug','release'):
        assert ids=={str(i):k for i,k in table(root/mode/'link/src').items() if k in set(ids.values())}
        assert suite==read(root/(mode+'-checks.json'))
        journal=read(root/(mode+'-save.json'))
        assert journal['strict_slots']==[1,2,3,4] and journal['renamed_pair'] and len(journal['states'])==11
        images=modes[mode]
        name,h=archive(mode,images,edition=1480,previous=PRIOR,debug_only_images=('nes-v47.bi3','nes-mn4.bi3','nes-m36.bi3'),root=root,dest=dest,instructions=GUIDE,prior_images=42)
        with ZipFile(dest/name) as z,ZipFile(PRIOR/'handoff'/name.replace('1480','1479')) as old:
            assert z.testzip() is None and sha((dest/name).read_bytes())==h
            assert not any(n.lower().endswith(('.nes','.nsv','.srm')) for n in z.namelist())
            changed={f[8:] for f in z.namelist() if f.endswith('.bi3') and z.read(f)!=old.read(f)}
            assert changed==images.keys()
            assert all(z.read('sd2snes/'+k)==v for k,v in images.items())
            report['files'][name]=dict(sha256=h,firmware_bytes=len(z.read('sd2snes/firmware.stm')),journal=journal)
    (dest/'SHA256.txt').write_text(''.join(v['sha256']+'  '+n+'\n' for n,v in report['files'].items()))
    (REPO/'analysis/nes-fps1480.json').write_text(json.dumps(report,indent=2)+'\n',newline='\n')


if __name__=='__main__':build('edge')
