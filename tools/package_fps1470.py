# SPDX-License-Identifier: MIT
"""Bind the V47 shared reader, blank-row collectors and linked SD pair to their checks."""
from play_fps1470 import OUT,BASE,REPO
from rtl_fps1470 import REVIEW,KEYS,N
from arm_fps1470 import EXISTING,table
from package_boards1311 import timing,sha,encode,decode
from package_boards1362 import inputs
from image_cart1413 import check_sram
from package_fps1427 import archive
from zipfile import ZipFile
from statistics import mean
import json,sys,re
from supply_fps1427 import schedule

GUIDE="""1469의 sd2snes 폴더와 세이브를 백업하고 한 판본의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요.
닌자거북이 2 한글판에서 슬롯 1을 로드한 뒤 2스테이지 물가에서 20초 이상 조작하지 마세요.
디버그판은 60초 자동 종료까지 기다려 주세요. 2~3회 반복하면 시작 시점에 따른 차이를 확인할 수 있습니다.
회차별 nes-frame, nes-game-last, nes-progress, nes-stop 파일을 보관하세요.
배포판에서는 물결, 상태창, 캐릭터와 적의 잔상, 스크롤, L+R 메뉴와 퀵로드를 확인하세요.
다른 게임에서도 대화창 경계나 화면 전환에 잘리는 줄이 있는지 확인하세요.
문제가 있으면 1469의 sd2snes 폴더 전체를 복원하세요."""

REWORK={'v47':('fit-carry','carry'),'axd':('fit-axd','ready'),'cs1':('fit-cs1','count'),
        'fk':('fit-fk','bus'),'vrc6':('fit-select2','select2'),'ex5':('fit-boot','boot')}


def read(f):
    return json.loads(f.read_bytes())


def verify(k):
    old=REVIEW/k/'board'
    board=old
    fit=OUT/k/'fit'
    if k in REWORK:
        path,folder=REWORK[k]
        fit=OUT/path
        board=OUT/folder/k
    original,final=inputs(old),inputs(board)
    assert final==inputs(fit/'inputs') and original.keys()==final.keys()
    changed={name for name in final if final[name]!=original[name]}
    if k=='v47':
        assert changed=={'rtl/nes.v','nes_native_arbiter165.sv','nes_rom_loader.sv','nes_rom_service.sv'}
        assert {n for n,h in inputs(OUT/'active/v47').items() if h!=final[n]}=={'nes_rom_loader.sv'}
    elif k=='ex5':
        assert changed=={'nes_source_epoch207.sv','nes_rom_spi.sv'}
    elif k=='vrc6':
        assert changed=={'nes_sink_bus165.sv','nes_rom_spi.sv'}
    elif k in REWORK:
        assert changed==({'nes_sink_bus165.sv'} if k in ('fk','vrc6') else {'nes_rom_loader.sv'})
    else:
        assert not changed
    prior=read(REVIEW/'review.json')[k]
    assert all(original[n]==h for n,h in prior['inputs'].items())
    name='nes-'+k+'.bi3'
    with ZipFile(BASE/'handoff/NES-1469-RELEASE-SD-ROOT.zip') as z:
        prev=z.read('sd2snes/'+name)
        if k=='v47':assert decode(prev)==(REVIEW/k/'fit/board.rbf').read_bytes()
        else:assert sha(prev)==prior['old_image']
    t=timing(fit)
    if len((fit/'sram.tsv').read_text().splitlines())>1:
        check_sram(k,fit,t)
    else:
        live=(fit/'inputs/nes_live_joint.sv').read_text()
        check_sram('mxr' if re.search(r'assign\s+sram_drive\s*=\s*0;',live) else 'v26',fit,t)
    raw=(fit/'board.rbf').read_bytes()
    compressed=encode(raw)
    assert len(compressed)<=1048576 and decode(compressed)==raw
    t.update(previous=sha(prev),image=sha(compressed),rbf=sha(raw))
    return t,compressed


def passed(log,pattern):
    text=(OUT/(log+'-vsim.log')).read_text(errors='replace')
    assert '# Errors: 0,' in text and '** Fatal' not in text,log
    return next(line.strip('# ') for line in text.splitlines() if pattern in line)


def build(trial):
    root=OUT/trial
    ids=read(root/'selectors.json')
    keys=set(ids.values())-EXISTING
    assert keys==set(KEYS) and len(ids)==61
    routes=read(root/'routes.json')
    assert set(routes.values())==keys|{'v47'} and all(ids[i]==k for i,k in routes.items())
    assert read(root/'v47-check.json')['retail']['menu_released']
    suite=read(root/'release-checks.json')
    assert set(ids)==set(suite) and len({tuple(x) for x in suite.values()})==1
    reference=read(OUT/'baseline.json')
    service=read(OUT/'supply.json')
    idle=read(root/'idle.json')
    assert idle['frames']==N
    for i in range(N):passed(f'replay-1338-idle{i}','PASS replay')
    assert service['prior']['visible']==0
    for phase in ['new1','new2']:
        assert service[phase]['samples']==77151 and service[phase]['max_latency']<=7
        assert service[phase]['visible']>0 and service[phase]['replies']>service['prior']['replies']
    for k,row in idle['service_ms'].items():
        observed,_=schedule(OUT/k,'slot')
        assert all(observed[n]==service[k][n] for n in ('grants','visible','clocks','replies'))
        service[k]['max_cyclic_gap_ms']=observed['max_cyclic_gap_ms']
        service[k]['cold_mean_ms']=round(mean(v[0] for v in row[:2]),4)
        service[k]['warm_mean_ms']=round(mean(v[0] for v in row[2:]),4)
    report=dict(edition=1470,baseline=reference,physical_1470=False,selectors=ids,routes=routes,
                service=service,conditional_service_ms=idle['service_ms'],
                reads=[r['rom_reads'] for r in idle['tiles']],pixels=idle['pixels_sha256'],
                collector_fixture='p675, scanline rank surrogate on 11-bit OBJ ports, ordinary mode',
                fit={},files={})
    images={}
    for k in ['v47',*sorted(keys)]:
        t,data=verify(k)
        if k!='v47':
            passed('replay-1338-'+k,'PASS replay')
            pins=read(root/(k+'-pins.json'))
            assert pins['pixels']==next(iter(suite.values()))[0] and pins['certificates']
            t['collector']=pins
        if k in REWORK:
            test='bus' if k in ('fk','vrc6') else 'epoch' if k=='ex5' else 'loader'
            if k=='ex5':t['boot']=passed('boot-ex5','PASS boot')
            if k=='vrc6':t['select']=passed('select-vrc6','PASS select')
            t['equivalence']=passed(test+'-'+k,'PASS '+test)
        images['nes-'+k+'.bi3']=data
        report['fit'][k]=t
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    for mode in ('debug','release'):
        assert ids=={str(i):k for i,k in table(root/mode/'link/src').items() if k in EXISTING|keys}
        assert suite==read(root/(mode+'-checks.json'))
        journal=read(root/(mode+'-save.json'))
        assert journal['strict_slots']==[1,2,3,4] and journal['renamed_pair'] and journal['tmnt_slot_bytes']==21264
        name,h=archive(mode,images,edition=1470,previous=BASE,root=root,dest=dest,instructions=GUIDE,prior_images=42)
        with ZipFile(dest/name) as z:
            assert not any(n.lower().endswith(('.nes','.nsv','.srm')) for n in z.namelist())
            report['files'][name]=dict(sha256=h,firmware_bytes=len(z.read('sd2snes/firmware.stm')),journal=journal)
    (dest/'SHA256.txt').write_text(''.join(v['sha256']+'  '+n+'\n' for n,v in report['files'].items()))
    (REPO/'analysis/nes-fps1470.json').write_text(json.dumps(report,indent=2)+'\n',newline='\n')


if __name__=='__main__':
    if sys.argv[1]=='trial':build('trial')
    else:
        for k in sys.argv[1:]:
            print(k,verify(k)[0]['min_slack_ns'],flush=True)
