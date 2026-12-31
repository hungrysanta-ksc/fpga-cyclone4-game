# SPDX-License-Identifier: MIT
"""Pin inherited FPGA images and restrict replacements to verified V47 builds."""
from board_fps1471 import REPO
from board_fps1474 import BASE,OUT,inherited,primary_oam
from package_fps1470 import read,archive,sha,inputs,timing,encode,decode,check_sram
from arm_review1468 import table
from zipfile import ZipFile
from tempfile import TemporaryDirectory
from pathlib import Path
import json,re,sys,shutil

GUIDE="""닌자거북이 2 한글판의 슬롯 2를 불러온 뒤 보트 위에서 좌우 이동과 점프를 반복하세요.
첫 실행은 적이 많이 남은 상태로 움직이고 다음 실행은 공격도 섞어 주세요. 비교용으로 한 번은 무입력으로 기다리세요.
디버그판은 로드가 끝난 뒤 60초에 자동 종료됩니다. 각 회차의 nes-game-last, nes-progress, nes-frame, nes-stop 파일을 함께 보관하세요.
배포판에서 점멸, 적과 주인공이 겹칠 때의 앞뒤 순서, 물결, L+R 메뉴, 퀵세이브와 로드를 확인하세요.
복원할 때에는 백업한 sd2snes 폴더 전체를 사용하세요."""


def audit():
    routes=read(OUT/'trial/selectors.json')
    report={}
    with ZipFile(BASE/'handoff/NES-1473-RELEASE-SD-ROOT.zip') as z:
        for k in sorted(set(routes.values())):
            root=inherited(k)
            data=z.read('sd2snes/nes-'+k+'.bi3')
            assert decode(data)==(root.parent/'board.rbf').read_bytes(),k
            fit=(root.parent/'board.fit.rpt').read_text(errors='replace')
            def value(name):
                return int(re.search(name+r'\s*;\s*([0-9]+)\s*/',fit).group(1))
            owned='rank_valid[owner]' in (root/'nes_native_compact181.sv').read_text()
            if not owned:
                # Check the common conversion on copies. This is not FIT or timing closure.
                with TemporaryDirectory(dir=OUT) as temp:
                    dest=Path(temp)
                    for file in ('rtl/ppu.sv','rtl/nes.v','nes_probe.sv','nes_live_joint.sv',
                                 'nes_native_capture201.sv','nes_native_frame201.sv',
                                 'nes_native_planes165.sv','nes_native_compact181.sv'):
                        (dest/file).parent.mkdir(exist_ok=True)
                        shutil.copyfile(root/file,dest/file)
                    primary_oam(dest)
                    assert 'rank_valid[owner]' in (dest/'nes_native_compact181.sv').read_text()
            report[k]=dict(sha256=sha(data),primary_1473=owned,ids=[int(i) for i,v in routes.items() if v==k],
                           prior_LAB=value('partially or completely used'),prior_M9K=value('M9Ks'))
    assert len(report)==42
    print([k for k,v in report.items() if v['primary_1473']])
    print(report['v47'])
    (OUT/'audit.json').write_text(json.dumps(report,indent=2))


def verify(k='v47',compact=False):
    fit=OUT/k/('fit2' if compact else 'fit')
    src=OUT/('hold' if compact else 'active')/k
    before=inherited(k)
    tested=inputs(OUT/'active'/k)
    final=inputs(src)
    assert final==inputs(fit/'inputs') and tested.keys()==final.keys()
    assert {n for n in final if final[n]!=tested[n]}==({
        'nes_capture_lease201.sv','nes_run_observer134.sv','nes_screen_status151.sv'} if compact else set())
    prior=inputs(before)
    assert prior.keys()==tested.keys() and {n for n in tested if tested[n]!=prior[n]}=={
        'board.sdc','nes_live_joint.sv','nes_native_capture201.sv','nes_native_compact181.sv',
        'nes_native_frame201.sv','nes_native_planes165.sv','nes_ppu_history157.sv',
        'nes_probe.sv','nes_reject_witness180.sv','nes_run_observer134.sv','rtl/nes.v','rtl/ppu.sv'}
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
    samples={k:read(root/(k+'.json')) for k in ['idle803','jump18','jump50']}
    for key,case in samples.items():
        assert case['capture'][0]['old']['errors']=='0002000'
        assert len(case['capture'])==case['display']['frames']
        for i,pair in enumerate(case['capture']):
            assert pair['new']['valid']=='1' and int(pair['new']['errors'],16)==0
            for version,stem in [('old','old'),('new','idle')]:
                line=passed(OUT/key/f'replay-1338-{stem}{i}-vsim.log','CAPTURE pins=')
                assert dict(re.findall(r'(\w+)=(\w+)',line))==pair[version]
    from history_fps1474 import verify as verify_history
    ring=OUT/'history/history1474-vsim.log'
    history=verify_history(ring.read_text(errors='replace'))
    assert history==read(OUT/'history/decoded.json')
    assert history==verify_history((OUT/'history-reference/history1474-vsim.log').read_text(errors='replace'))
    alt,_=verify(compact=True)
    report=dict(edition=1474,selected='active',alternative_not_shipped=alt,physical_1474=False,measured=read(OUT/'measured.json'),
        selectors=ids,routes=routes,prior_images=audit_data,fit={'v47':t},files={},
        checks=samples,owner_fixture=next(iter(owners.values())),legacy_fixtures=next(iter(suite.values())),
        emulator=read(OUT/'play/sweep.json'),history_cases=len(history),
        lease=passed(OUT/'lease-vsim.log','PASS lease'),spi=passed(OUT/'shift-vsim.log','PASS snapshot'))
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    for mode in ('debug','release'):
        assert ids=={str(i):k for i,k in table(root/mode/'link/src').items() if k in set(ids.values())}
        assert suite==read(root/(mode+'-checks.json'))
        journal=read(root/(mode+'-save.json'))
        assert journal['strict_slots']==[1,2,3,4] and journal['renamed_pair'] and len(journal['states'])==5
        name,h=archive(mode,images,edition=1474,previous=BASE,root=root,dest=dest,instructions=GUIDE,prior_images=42)
        with ZipFile(dest/name) as z,ZipFile(BASE/'handoff'/name.replace('1474','1473')) as old:
            assert z.testzip() is None and sha((dest/name).read_bytes())==h
            assert not any(n.lower().endswith(('.nes','.nsv','.srm')) for n in z.namelist())
            changed={f[8:] for f in z.namelist() if f.endswith('.bi3') and z.read(f)!=old.read(f)}
            assert changed==images.keys()
            assert all(z.read('sd2snes/'+k)==v for k,v in images.items())
            report['files'][name]=dict(sha256=h,firmware_bytes=len(z.read('sd2snes/firmware.stm')),journal=journal)
    (dest/'SHA256.txt').write_text(''.join(v['sha256']+'  '+n+'\n' for n,v in report['files'].items()))
    (REPO/'analysis/nes-fps1474.json').write_text(json.dumps(report,indent=2)+'\n',newline='\n')


if __name__=='__main__':
    if sys.argv[1]=='audit':audit()
    elif sys.argv[1]=='trial':build(sys.argv[1])
    else:print(verify()[0])
