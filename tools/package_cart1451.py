# SPDX-License-Identifier: MIT
"""Verify the new MMC5 image, the linked ARM and the complete SD roots."""
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from struct import unpack_from
from zipfile import ZipFile
from zlib import crc32
from prepare_boards1311 import REPO
from prepare_cart1451 import ARM, BASE, OUT, PRIOR, MODES, GAMES
import image_nes_slots1300 as pgm
from package_boards1311 import sha,encode,decode,timing
from package_fps1427 import archive

GUIDE="""한 판본의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요. 기존 세이브는 먼저 백업하세요.
firmware.stm이 바뀌고 nes-jbk.bi3가 추가됩니다. 기존 nes-jbr.bi3는 일본판용으로 남겨 두세요.
천지를 먹다 2 (K)는 전투 중 저장한 1번 슬롯에서 A를 반복 입력해 공격 결과가 뜰 때 전장과 대사창 경계를 확인하세요.
저스트 브리드 v1.6 한글판은 새 게임으로 시작해 마을 이동과 대화, 게임 내 저장 및 재실행, 빈 슬롯 퀵세이브와 퀵로드를 확인하세요.
두 게임 모두 L+R과 메뉴 복귀를 확인하세요. 디버그판은 60초 제한이 있어 긴 오프닝 진행은 배포판을 권장합니다."""

BOARDS={'jbk':('jbr','trial07','fit07')}

def image(k):
    case,build,trial=BOARDS[k]
    root=OUT/case
    fit=root/trial
    from jbr1451_board import BASE as old
    def files(b):
        return {f.relative_to(b).as_posix():sha(f.read_bytes()) for f in b.rglob('*') if f.is_file()}
    current=files(root/build/k)
    assert current==files(fit/'inputs')
    from loader_jbk1451 import generate as board,verify
    verify()
    board(root/'rebuild'/k)
    assert current==files(root/'rebuild'/k)
    prior=files(old)
    assert not prior.keys()-current.keys()
    changed=sorted(n for n in current if current[n]!=prior.get(n))
    assert 'nes_checkpoint_memory.sv' in changed and 'nes_native_spi165.sv' in changed
    from image_cart1413 import check_sram
    info=timing(fit)
    check_sram(k,fit,info)
    info.update(inputs_checked=len(current),modified=changed)
    raw=(fit/'board.rbf').read_bytes()
    blob=encode(raw)
    assert raw and decode(blob)==raw and len(blob)<=1048576
    with TemporaryDirectory(prefix='nes1451-') as tmp, patch.object(pgm,'LINK',ARM.resolve()), patch.object(sys,'argv',[]):
        work=Path(tmp)
        (work/'board.rbf').write_bytes(raw)
        (work/'nes-m4b.bi3').write_bytes(blob)
        pgm.check(work)
        proof=json.loads((work/'programmer/result.json').read_text())
        assert proof['passed'] and proof['image_sha256']==sha(blob) and proof['rbf_sha256']==sha(raw)
    info.update(rbf_sha256=sha(raw),image_sha256=sha(blob),image_bytes=len(blob),
                programmer_sha256=proof['programmer_sha256'])
    (OUT/f'nes-{k}.bi3').write_bytes(blob)
    (OUT/f'{k}-fit.json').write_text(json.dumps(info,indent=2)+'\n')
    print('PASS',k,len(blob),info['min_slack_ns'],flush=True)

def load(path):
    return json.loads(path.read_bytes())

def regress():
    import regress_cart1446 as test
    with patch.multiple(test,ARM=ARM,BASE=BASE,OUT=OUT):
        test.main()

def replay():
    results={}
    for prefix in ['1450','beta']:
        test=load(OUT/'battle'/(prefix+'-debug.json'))
        assert test==load(OUT/'battle'/(prefix+'-release.json'))
        faults=[sum(t[3] for t in e['late']) for e in test['events']]
        assert faults==([5729,0,5729,5729,0,0] if prefix=='1450' else [0]*6)
        results[prefix]=dict(missing_first_write_pixels=faults,hdma=test['events'][0]['phases'],
                             normal_digest=test['report']['pixels_sha256'])
    assert results['1450']['normal_digest']==results['beta']['normal_digest']
    lag={}
    for scene in ['','ladder-','mixed-','reentry-']:
        doc=load(OUT/'lag-tests'/('equivalent-trial-vs-'+scene+'beta-comparison.json'))
        assert doc['profile']=='beta' and doc['board']=='c7'
        assert doc['versions']['candidate']==doc['versions']['second']
        lag[scene.rstrip('-') or 'directed']={key:doc[key] for key in ('line_checks','guards','pin_frames')}
    return dict(battle=results,lag_control=lag)

def jbk_replay():
    tested=OUT/'jbr/trial06'
    selected=OUT/'jbr'/BOARDS['jbk'][1]
    def inputs(root):
        board=root/'jbk'
        return {f.relative_to(board).as_posix():sha(f.read_bytes()) for f in board.rglob('*') if f.is_file()}
    a,b=inputs(tested),inputs(selected)
    assert a.keys()==b.keys() and [k for k in a if a[k]!=b[k]]==['nes_rom_loader.sv']
    for log,marker in [(tested/'sim/jbk-vsim.log','PASS SAVE STOP cold LOAD 64 fetches 61440 pixels'),
                       (tested/'replay-1451-jbk-vsim.log','PASS checked D0 D1 D2 D3'),
                       (selected/'boot-jbk-vsim.log','debug and fast boot, capture, retire, retained restart, wrong length, STOP')]:
        data=log.read_text(errors='replace')
        assert marker in data and '# Errors: 0,' in data,log
    arm=load(tested/'arm-beta.json')
    assert arm['debug']['pixels_sha256']==arm['release']['pixels_sha256']
    assert all(arm[m]['frames']==4 for m in MODES)
    return dict(seed_frame=4800,preloaded_chr_bytes=262128,live_pixels=61440,arm=arm,
                separately_tested=['nes_rom_loader.sv'],idle_combinations=2048)

def package():
    metrics=load(OUT/'lag/metrics.json')
    regression=replay()
    regression['jbk']=jbk_replay()
    fits={}
    routes={mode:load(ARM/f'{mode}-routes.json') for mode in MODES}
    retained=load(ARM/'retained.json')
    assert len(retained)==14 and all(row['accepted']==116 and not row['changed'] for row in routes.values())
    ff=load(OUT/'ff.json')
    dq=load(OUT/'dq.json')
    assert all(not ff[k]['scene']['changed_pixels'] for k in ('item','menu','boss'))
    assert [dq[k]['frames'] for k in ('north','turn')]==[6,12]
    updates={}
    for k,(case,_,trial) in BOARDS.items():
        image(k)
        fit=load(OUT/f'{k}-fit.json')
        blob=(OUT/f'nes-{k}.bi3').read_bytes()
        assert sha(blob)==fit['image_sha256'] and fit['STA_checks']==57 and fit['min_slack_ns']>=0
        assert sha((OUT/case/trial/'board.rbf').read_bytes())==fit['rbf_sha256']
        fits[k]=fit
        updates['nes-'+k+'.bi3']=blob
    jbr=load(OUT/'jbr-turn.json')
    assert jbr['frames']==14 and jbr['strips']
    checks={}
    for k,(chip,name,words) in GAMES.items():
        arm=load(ARM/f'{k}-check.json')
        assert arm['retail']['menu_released']
        saves=[load(ARM/(n+'-save.json')) for n in {'gim':['gima','gimb'],'lag':['laga'],'jbr':['jbra'],'jbk':['jbk']}[k]]
        assert all(slot['bytes']==words*8 and list(MODES)==slot['modes'] for slot in saves)
        if k=='jbk':
            state=OUT/'jbr/trial06/sim/jbk-gameplay.bin'
            assert saves[0]['payload_sha256']==sha(state.read_bytes())
        checks[k]=dict(id=hex(chip),menu=arm,saves=saves)
    for k in ('cool','m5u'):
        save=load(ARM/f'{k}-save.json')
        assert list(MODES)==save['modes']
        checks[k]=save
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    files={}
    for mode in MODES:
        name,h=archive(mode,updates,edition=1451,previous=PRIOR,root=ARM,dest=dest,instructions=GUIDE,new_files=("nes-jbk.bi3",),prior_images=40)
        with ZipFile(dest/name) as z:
            fw=z.read('sd2snes/firmware.stm')
            assert fw[:4]==b'STM3' and (b'debug1451' in fw)==(mode=='debug')
            size,crc,inv=unpack_from('<III',fw,8)
            assert size+512==len(fw) and crc32(fw[512:])==crc==inv^0xffffffff
            assert not any(n.endswith(('.nes','.nsv','.srm')) for n in z.namelist())
            assert sum(n.startswith('sd2snes/nes-') for n in z.namelist())==41
        files[name]=dict(sha256=h,firmware_bytes=len(fw),firmware_sha256=sha(fw))
    (dest/'SHA256.txt').write_bytes(''.join(v['sha256']+'  '+n+'\n' for n,v in files.items()).encode())
    report=dict(edition=1451,prior=1450,arm_base=1450,files=files,images=41,retained=retained,routes=routes,
                checks=checks,fit=fits,ff3=ff,dq4=dq,jbr=jbr,metrics=metrics,regression=regression,physical_verified=False)
    (REPO/'analysis/nes-cart1451.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(files)

if __name__=='__main__':
    for k in sys.argv[1:] or ['package']:
        if k=='package':package()
        elif k=='regress':
            regress()
            import turn_jbr1448 as test
            with patch.multiple(test,ARM=ARM,BASE=BASE,OUT=OUT):
                test.main()
        elif k=='lag':
            import lagbench1450 as lab
            with patch.multiple(lab,ARM=ARM,PREV=BASE,OUT=OUT):
                for scene in ('ladder','reentry','mixed','directed'):
                    lab.test(scene)
        else:image(k)
