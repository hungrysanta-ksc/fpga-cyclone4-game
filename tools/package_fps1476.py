# SPDX-License-Identifier: MIT
"""Bind the two 1476 ARM editions to unchanged 1475 FPGA images and replay evidence."""
from board_fps1471 import REPO
from rtl_fps1476 import BASE,OUT
from package_fps1470 import read,archive,sha
from arm_review1468 import table
from measure_fps1476 import physical
from zipfile import ZipFile
import json,re

GUIDE="""기존 sd2snes 폴더와 저장 파일을 백업하고 한 판의 sd2snes 폴더 전체를 복사하세요.
닌자거북이 2 한글판의 슬롯 3을 불러오세요. 1·2회는 보트에서 이동과 공격, 3회는 무입력으로 측정하세요.
4·5회는 슬롯 4에서 시작해 오른쪽으로 진행하며 공격하세요. 다른 슬롯에 덮어쓰지 마세요.
디버그판은 퀵로드 후 마지막 RUN부터 60초에 자동 종료됩니다. 회차별 nes-game-last, nes-progress, nes-frame, nes-stop을 함께 보관하세요.
배포판에서 물결과 고정 상태창의 경계, 피격 점멸, 적과 주인공의 겹침, L+R 메뉴와 퀵로드를 확인하세요."""


def passed(log,pattern):
    text=log.read_text(errors='replace')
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
    images={}
    owners=read(root/'release-owner.json')
    assert owners==read(root/'debug-owner.json') and set(owners)==set(ids) and len(set(owners.values()))==1
    full=read(root/'release-full.json')
    assert full==read(root/'debug-full.json') and set(full)==set(ids) and len(ids)==76
    assert all(v[1]==1562 for v in full.values()) and len({v[0] for v in full.values()})==1
    transition=read(root/'release-transition.json')
    assert set(transition)==set(ids) and len(set(transition.values()))==1
    assert transition==read(root/'debug-transition.json')
    captures={}
    for key,n in [('boat',18),('next',14)]:
        passed(OUT/key/'slot-vsim.log','PASS pin capture')
        rows=read(OUT/key/'compare.json')
        assert len(rows)==n
        for i,row in enumerate(rows):
            line=passed(OUT/key/f'replay-1338-idle{i}-vsim.log','CAPTURE pins=')
            assert dict(re.findall(r'(\w+)=(\w+)',line))==row and row['owned']=='1'
        captures[key]=rows
        assert all(x['valid']=='1' and int(x['errors'],16)==0 and x['patcherr']=='00' for x in rows)
    keys=['boat','next','attack','mix','jump18','jump50','idle803','pressure']
    strides=[f'stride-{step}-{i}' for step in [2,3,4] for i in range(step)]
    tests={}
    for key in keys+strides:
        pair=tests[key]={}
        for name in ['base',trial]:
            d=read(OUT/f'{name}-{key}-release.json')
            if key in captures:
                assert d['indices']==[i for i,r in enumerate(captures[key]) if r['valid']=='1']
            if name==trial and key in keys:
                assert dict(d,thumb=0)==dict(read(OUT/f'{trial}-{key}-debug.json'),thumb=0)
            r=pair[name]={k:d[k] for k in ['pixels_sha256','frames','maps','wire','seal','obj','bulk','thumb','indices','warm_map_bytes']}
            if key in keys[:4]+strides:
                client=read(OUT/f'client-{key}-{name}.json')
                assert len(client)==d['frames'] and all(225<=b['scanline']<262 for b in client)
                if name=='base':base=[b['rgb'] for b in client]
                else:assert base==[b['rgb'] for b in client]
                r['receiver']=dict(begin_ack=sum(b['begin_ack'] for b in client),
                                   seal_ack=sum(b['seal_ack'] for b in client),
                                   after_seal_bytes=sum(sum(b['dma']) for b in client),
                                   full_2048=sum(b['dma'].count(2048) for b in client),
                                   ack_lines=[b['scanline'] for b in client])
        assert pair['base']['pixels_sha256']==pair[trial]['pixels_sha256']
    for key in ['boat','attack','mix']:
        pair=tests[key]
        for k in ('begin_ack','seal_ack','after_seal_bytes'):
            assert pair[trial]['receiver'][k]<pair['base']['receiver'][k]
    assert all(tests[k][trial]['receiver']['begin_ack']<tests[k]['base']['receiver']['begin_ack'] for k in strides)
    pc={}
    for key in ['attackXY','stillXY','nextattackXY','rightattackXY']:
        pc[key]=read(OUT/(key+'.json'))
        a=pc[key][0]
        assert a['frames']==3606 and a['end']==60 and a['changed']>0
    obj={}
    for start in [240,420]:
        item=read(OUT/f'objects-{start}.json')
        assert item[trial]['trace']==item['base']['trace']
        assert item[trial]['tiles']<item['base']['tiles'] and item[trial]['bulk']<item['base']['bulk']
        obj[start]=item
    report=dict(transition=next(iter(transition.values())),obj_fixture=obj,previous_hardware=physical(),edition=1476,physical_1476=False,previous_images=1475,clock_hz=21477272,
        selectors=ids,routes=routes,files={},mesen=pc,captures=captures,tests=tests,
        owner_fixture=next(iter(owners.values())),legacy_fixtures=next(iter(suite.values())),
        full_map=next(iter(full.values())))
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    for mode in ('debug','release'):
        assert ids=={str(i):k for i,k in table(root/mode/'link/src').items() if k in set(ids.values())}
        assert suite==read(root/(mode+'-checks.json'))
        journal=read(root/(mode+'-save.json'))
        assert journal['strict_slots']==[1,2,3,4] and journal['renamed_pair'] and len(journal['states'])==7
        name,h=archive(mode,images,edition=1476,previous=BASE,root=root,dest=dest,instructions=GUIDE,prior_images=42)
        with ZipFile(dest/name) as z,ZipFile(BASE/'handoff'/name.replace('1476','1475')) as old:
            assert z.testzip() is None and sha((dest/name).read_bytes())==h
            assert not any(n.lower().endswith(('.nes','.nsv','.srm')) for n in z.namelist())
            changed={f[8:] for f in z.namelist() if f.endswith('.bi3') and z.read(f)!=old.read(f)}
            assert changed==images.keys()
            assert all(z.read('sd2snes/'+k)==v for k,v in images.items())
            report['files'][name]=dict(sha256=h,firmware_bytes=len(z.read('sd2snes/firmware.stm')),journal=journal)
    (dest/'SHA256.txt').write_text(''.join(v['sha256']+'  '+n+'\n' for n,v in report['files'].items()))
    (REPO/'analysis/nes-fps1476.json').write_text(json.dumps(report,indent=2)+'\n',newline='\n')


if __name__=='__main__':build('release1476')
