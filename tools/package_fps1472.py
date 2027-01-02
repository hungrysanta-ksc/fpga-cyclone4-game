# SPDX-License-Identifier: MIT
"""Ship only images matching signed-off inputs, active selectors and clean collateral."""
from board_fps1471 import REPO
from rtl_fps1472 import BASE,OUT
from board_fps1472 import EXTRA
from pad_fps1472 import source
from package_fps1470 import read, archive, sha, inputs, timing, encode, decode, check_sram
from zipfile import ZipFile
from arm_review1468 import table
import json,re,sys

GUIDE="""이전 sd2snes 폴더와 세이브를 백업한 뒤 한 판본의 sd2snes 폴더 전체를 덮어쓰세요.
디버그판은 60초 자동 종료 후 nes-game-last, nes-progress, nes-frame, nes-stop 파일을 보관하세요.
파이어 엠블렘 두 판본은 1471과 같은 동선으로 초반 맵과 전투를 진행하세요.
클래식 패드의 X는 A 연사, Y는 B 연사입니다. 두 판본과 외전에서 일반 버튼과 비교하세요.
악마성 전설은 계단 위 오른쪽 박쥐에게 피격된 뒤 깜박임과 스크롤을 확인하세요.
배트맨은 초반과 스테이지 전환을 포함해 1471과 같은 동선으로 이동하세요.
닌자거북이 2는 슬롯 2를 불러오고 보트에서 조작하지 않고 기다리세요. 슬롯 1도 따로 확인하세요.
배포판에서 화면 전환, 퀵세이브와 로드, L+R 메뉴를 확인하세요. 이상이 있으면 1471 폴더 전체를 복원하세요."""

HELD={'gim'}
KEYS=sorted((set(EXTRA)|{'vrc6','f7u'})-HELD)


def verify(k):
    folder,target=('carry','fit3') if k in ('gim','bnd') else ('compact','fit2') if k=='f7u' else ('active','fit')
    fit=OUT/k/target
    src=OUT/folder/k
    before=source(k)
    expected={'rtl/nes.v'}
    if k=='vrc6':expected.add('nes_rom_service.sv')
    if k in ('f7u','gim'):expected.add('nes_rom_spi.sv')
    if k in ('bnd','gim'):expected.add('nes_rom_loader.sv')
    original,final=inputs(before),inputs(src)
    assert final==inputs(fit/'inputs') and original.keys()==final.keys()
    assert {n for n in final if final[n]!=original[n]}==expected
    with ZipFile(BASE/'handoff/NES-1471-RELEASE-SD-ROOT.zip') as z:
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
    controls={'f7u':passed('boot-f7u','PASS boot')}
    if 'gim' in KEYS:controls['gim']=passed('boot-gim','PASS boot')
    for k in ('gim','bnd'):
        if k in KEYS:controls['loader-'+k]=passed('loader-'+k,'PASS loader')
    service={}
    for f in ['vrc6','f7u']:
        assert (OUT/f/'results.json').exists()
        s=read(OUT/f/'results.json')
        for phase in ['new1','new2']:
            assert s[phase]['samples']>76000 and s[phase]['max_latency']<=7
            assert s[phase]['visible']>0 and s[phase]['replies']>s['prior']['replies']
        service[f]=s
    report=dict(edition=1472,measured=read(OUT/'measured.json'),physical_1472=False,selectors=ids,
                service=service,controls=controls,routes=routes,fit={},files={},held=sorted(HELD),
                boards1471=read(OUT/'boards.json'),poll=read(OUT/'poll/game.json'),
                checks={k:read(root/(k+'.json')) for k in ('ordinary','dense','motion','fire','split')})
    motion=report['checks']['motion']
    assert motion['after']['pixels_sha256']==motion['display']['pixels_sha256']
    assert motion['after']['warm_map_bytes']<motion['display']['warm_map_bytes']
    assert len(report['boards1471'])==42 and len(report['poll'])==3
    for sample in report['poll'].values():
        assert sample==[{'1':175,'0':175},{'2':175,'0':175}]
    images={}
    for k in KEYS:
        t,data=verify(k)
        images['nes-'+k+'.bi3']=data
        report['fit'][k]=t
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    for mode in ('debug','release'):
        assert ids=={str(i):k for i,k in table(root/mode/'link/src').items() if k in set(ids.values())}
        assert suite==read(root/(mode+'-checks.json'))
        journal=read(root/(mode+'-save.json'))
        assert journal['strict_slots']==[1,2,3,4] and journal['renamed_pair'] and len(journal['states'])==4
        name,h=archive(mode,images,edition=1472,previous=BASE,root=root,dest=dest,instructions=GUIDE,prior_images=42)
        with ZipFile(dest/name) as z,ZipFile(BASE/'handoff'/name.replace('1472','1471')) as old:
            assert z.testzip() is None and sha((dest/name).read_bytes())==h
            assert not any(n.lower().endswith(('.nes','.nsv','.srm')) for n in z.namelist())
            changed={f[8:] for f in z.namelist() if f.endswith('.bi3') and z.read(f)!=old.read(f)}
            assert changed==images.keys()
            assert all(z.read('sd2snes/'+k)==v for k,v in images.items())
            report['files'][name]=dict(sha256=h,firmware_bytes=len(z.read('sd2snes/firmware.stm')),journal=journal)
    (dest/'SHA256.txt').write_text(''.join(v['sha256']+'  '+n+'\n' for n,v in report['files'].items()))
    (REPO/'analysis/nes-fps1472.json').write_text(json.dumps(report,indent=2)+'\n',newline='\n')


if __name__=='__main__':
    if sys.argv[1] in ('trial','final'):build(sys.argv[1])
    else:
        for k in sys.argv[1:]:print(k,verify(k)[0]['min_slack_ns'],flush=True)
