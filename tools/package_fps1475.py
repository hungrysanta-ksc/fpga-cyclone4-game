# SPDX-License-Identifier: MIT
"""Pin inherited FPGA images and restrict replacements to verified V47 builds."""
from board_fps1471 import REPO
from board_fps1475 import BASE,OUT,inherited
from package_fps1470 import read,archive,sha,inputs,timing,encode,decode,check_sram
from arm_review1468 import table
from zipfile import ZipFile
import json,re,sys

GUIDE="""닌자거북이 2 한글판의 슬롯 2를 불러온 뒤 보트 위에서 좌우 이동과 점프를 반복하세요.
1·4회는 이동과 점프 회피, 2·5회는 공격 플레이, 3회는 무입력으로 진행하세요. 특히 50~60초의 적과 물결을 확인하세요.
디버그판은 로드가 끝난 뒤 60초에 자동 종료됩니다. 각 회차의 nes-game-last, nes-progress, nes-frame, nes-stop 파일을 함께 보관하세요.
배포판에서 점멸, 적과 주인공이 겹칠 때의 앞뒤 순서, 물결, L+R 메뉴, 퀵세이브와 로드를 확인하세요.
복원할 때에는 백업한 sd2snes 폴더 전체를 사용하세요."""


def audit():
    routes=read(OUT/'final/selectors.json')
    report={}
    with ZipFile(BASE/'handoff/NES-1474-RELEASE-SD-ROOT.zip') as z:
        for k in sorted(set(routes.values())):
            root=inherited(k)
            data=z.read('sd2snes/nes-'+k+'.bi3')
            assert decode(data)==(root.parent/'board.rbf').read_bytes(),k
            fit=(root.parent/'board.fit.rpt').read_text(errors='replace')
            def value(name):
                return int(re.search(name+r'\s*;\s*([0-9]+)\s*/',fit).group(1))
            wave='walk' in (root/'nes_native_compact181.sv').read_text()
            report[k]=dict(sha256=sha(data),wave=wave,ids=[int(i) for i,v in routes.items() if v==k],
                           prior_LAB=value('partially or completely used'),prior_M9K=value('M9Ks'))
    assert len(report)==42 and [k for k,v in report.items() if v['wave']]==['v47']
    print(report['v47'])
    (OUT/'audit.json').write_text(json.dumps(report,indent=2))


def verify(k='v47'):
    fit=OUT/k/'fit'
    tested=inputs(OUT/'active'/k)
    assert tested==inputs(fit/'inputs')
    prior=inputs(inherited(k))
    assert prior.keys()==tested.keys() and {n for n in tested if tested[n]!=prior[n]}=={
        'nes_native_frame201.sv','nes_native_compact181.sv','nes_native_raster181.sv'}
    t=timing(fit)
    assert t['min_slack_ns']>=0 and t['STA_checks']==57
    check_sram('v26',fit,t)
    raw=(fit/'board.rbf').read_bytes()
    compressed=encode(raw)
    assert len(compressed)<=1048576 and decode(compressed)==raw
    t.update(previous=read(OUT/'audit.json')[k]['sha256'],image=sha(compressed),rbf=sha(raw))
    return t,compressed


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
    t,data=verify()
    images={'nes-v47.bi3':data}
    owners=read(root/'release-owner.json')
    assert owners==read(root/'debug-owner.json') and set(owners)==set(ids) and len(set(owners.values()))==1
    audit_data=read(OUT/'audit.json')
    assert set(audit_data)==set(ids.values())
    samples={k:read(root/(k+'.json')) for k in ['idle803','jump18','jump50','attack','pressure']}
    for key,case in samples.items():
        assert len(case['capture'])==case['display']['frames']
        for i,pair in enumerate(case['capture']):
            assert pair['old']['errors']=='0000000'
            assert pair['old']['patcherr']==('08' if key=='pressure' else '00')
            assert pair['old']['valid']==('0' if key=='pressure' else '1')
            assert pair['new']['patcherr']=='00'
            assert pair['new']['valid']=='1' and int(pair['new']['errors'],16)==0
            for version,stem in [('old','old'),('new','idle')]:
                line=passed(OUT/key/f'replay-1338-{stem}{i}-vsim.log','CAPTURE pins=')
                assert dict(re.findall(r'(\w+)=(\w+)',line))==pair[version]
    full=read(root/'release-full.json')
    assert full==read(root/'debug-full.json') and set(full)==set(ids) and len(ids)==76
    assert all(v[1]==1562 for v in full.values()) and len({v[0] for v in full.values()})==1
    client={k:read(root/('receiver-'+k+'.json')) for k in samples if k!='pressure'}
    for k,pair in client.items():
        assert len(pair['prior'])==len(samples[k]['capture'])
        assert [r['rgb'] for r in pair['prior']]==[r['rgb'] for r in pair['new']]
    churn=read(root/'churn.json')
    assert sum(churn['final']['obj'])<sum(churn['baseline']['obj'])
    assert churn['final']['obj']==churn['debug']['obj'] and len({p['pixels'] for p in churn.values()})==1
    report=dict(edition=1475,physical_1475=False,measured_1474=read(OUT/'measured.json'),
        selectors=ids,routes=routes,prior_images=audit_data,fit={'v47':t},files={},
        checks=samples,owner_fixture=next(iter(owners.values())),legacy_fixtures=next(iter(suite.values())),
        full_map=next(iter(full.values())),receiver=client,churn=churn)
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    for mode in ('debug','release'):
        assert ids=={str(i):k for i,k in table(root/mode/'link/src').items() if k in set(ids.values())}
        assert suite==read(root/(mode+'-checks.json'))
        journal=read(root/(mode+'-save.json'))
        assert journal['strict_slots']==[1,2,3,4] and journal['renamed_pair'] and len(journal['states'])==5
        name,h=archive(mode,images,edition=1475,previous=BASE,root=root,dest=dest,instructions=GUIDE,prior_images=42)
        with ZipFile(dest/name) as z,ZipFile(BASE/'handoff'/name.replace('1475','1474')) as old:
            assert z.testzip() is None and sha((dest/name).read_bytes())==h
            assert not any(n.lower().endswith(('.nes','.nsv','.srm')) for n in z.namelist())
            changed={f[8:] for f in z.namelist() if f.endswith('.bi3') and z.read(f)!=old.read(f)}
            assert changed==images.keys()
            assert all(z.read('sd2snes/'+k)==v for k,v in images.items())
            report['files'][name]=dict(sha256=h,firmware_bytes=len(z.read('sd2snes/firmware.stm')),journal=journal)
    (dest/'SHA256.txt').write_text(''.join(v['sha256']+'  '+n+'\n' for n,v in report['files'].items()))
    (REPO/'analysis/nes-fps1475.json').write_text(json.dumps(report,indent=2)+'\n',newline='\n')


if __name__=='__main__':
    if sys.argv[1]=='audit':audit()
    elif sys.argv[1]=='final':build(sys.argv[1])
    else:print(verify()[0])
