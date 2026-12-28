# SPDX-License-Identifier: MIT
"""Bind the direct DMA receiver to the sender, placement and game regressions."""
import json
from struct import unpack_from
import sys
from zipfile import ZipFile
from zlib import crc32

from package_fps1427 import archive, FIRMWARE, sha
from prepare_boards1311 import REPO
from prepare_fps1435 import NAME, TREE, RTL, ARM, BASE, OUT, PRIOR, MODES
from pathlib import Path
from metrics_fps1433 import scan
from package_boards1311 import timing



HANDOFF=OUT/'handoff'
REPORT=REPO/'analysis/nes-fps1435.json'
GUIDE="""설정과 세이브를 백업해 두고 한 판본의 sd2snes 폴더 전체를 SD 루트에 덮어쓴 뒤 전원을 다시 켜세요.
1434에서 firmware.stm과 nes-m5u.bi3 두 파일이 변경됐습니다. 서로 다른 판본을 섞지 마세요. 원복 시 1434 두 파일을 함께 복구하세요.
Dragon Quest IV (K1.2).nes에서 매번 게임을 새로 실행하고 L+R로 한 슬롯만 불러오세요.
이무르 마을에서 방향키를 떼고 1초 기다리세요. 슬롯 1은 왼쪽 약 5초 후 아래로 한 번, 슬롯 2는 위로 약 3초 후 오른쪽으로 두 회차 진행하세요.
최초 방향키 입력부터 5.5초를 집계합니다. 한 회차마다 7초 이상 이동하고 L+R → EXIT TO MENU로 나오세요.
디버그판은 회차별로 frame, stop, game-last, progress 파일을 함께 보관하세요. 이동 계측은 드퀘4 한글판 전용입니다.
다른 게임에서는 상하·좌우 전환, 대화창과 상태창, 화면 경계, 물결 효과, 퀵로드 후 배경 잔상 여부를 확인하세요.
천지를 먹다 2, FF3, 캐슬바니아 3 미국판, 젤다 1과 2를 추천합니다. 기존 슬롯에 덮어쓰지 마세요.
ROM, 세이브, 개인 설정은 포함하지 않습니다."""


def load(name):
    return json.loads((OUT/(name+'.json')).read_bytes())


def baseline():
    runs=[]
    for suffix,slot in [('',1),(' (1)',2),(' (2)',2)]:
        r=scan(Path.home()/'Downloads',suffix,slot,1434)
        assert r['show']['count']==r['final_ack']['count'] and r['stop_menu_ok']
        runs.append(dict(slot=slot,shows=r['show']['count'],fps=r['show']['fixed_window_fps'],
                         gaps_over_60ms=r['gaps_above_60ms']))
    assert [r['shows'] for r in runs]==[165,164,163]
    return runs


def sender():
    test,axis,abort=map(load,['checks-motion','axis','abort'])
    firmware={m:sha((ARM/m/FIRMWARE).read_bytes()) for m in MODES}
    assert all(r['firmware']==firmware for r in (test,axis,abort))
    assert test['same_debug_release'] and axis['same_debug_release']
    assert len(test['active'])==len(axis['wire'])==71 and test['controls']==2
    assert abort['cold_replay'] and abort['cut_rows']['debug']==dict(prefix=32,stop=32,identity=32)
    slots=json.loads((OUT/'slot01.log').read_bytes())
    trace=json.loads((OUT/'trace01.log').read_bytes())
    assert slots['edition']==trace['edition']==1435 and slots['user_saves_unchanged']
    assert all(x['payloads_and_resume'] and not x['card_sectors_written'] for x in slots['arm'].values())
    assert trace['linked_restore'] and trace['mixed_identity_rejected'] and trace['invalid_commit_rejected']
    assert trace['neutral_did_not_trigger']
    north=load('north')
    assert north['frames']==40 and north['pixels_sha256']==json.loads((PRIOR/'north.json').read_bytes())['1434']['pixels']
    results={}
    for mode in MODES:
        prior=json.loads((PRIOR/f'scroll-prefix-{mode}.json').read_bytes())
        current=load('scroll-motion-'+mode)
        rows={}
        for key,data in current.items():
            old=prior[key]
            assert old['image_sha256']==data['image_sha256']
            assert data['warm_B']<=old['warm_B']
            rows[key]=dict(frames=data['frames'],before=old['warm_B'],after=data['warm_B'],
                           sha256=data['image_sha256'],packets=data['warm_packets'])
        results[mode]=rows
    assert results['debug']==results['release']
    return dict(firmware=firmware,profiles=len(axis['wire']),controls=test['controls'],
                scroll=results['debug'],turn=load('turn'),faults=abort['cut_rows'],
                cold_replay=abort['cold_replay'],restored=slots['arm'],pins=north['frames'])


def board():
    fit=load(RTL.name+'/verified')
    assert fit['image_sha256']==sha((RTL/NAME).read_bytes())
    assert fit['rbf_sha256']==sha((RTL/'fit/board.rbf').read_bytes())
    for k,v in timing(RTL/'fit').items():
        assert v==fit[k]
    assert (RTL/TREE/'nes_chr_snapshot.sv').read_bytes()==(RTL/'fit/inputs/nes_chr_snapshot.sv').read_bytes()
    rom=load(RTL.name+'/rom')
    assert rom['updated_rbf']==fit['rbf_sha256']
    assert sha((RTL/TREE/'sink-program.hex').read_bytes())==rom['selected']
    program=bytes.fromhex((RTL/TREE/'sink-program.hex').read_text())
    sim=load('column/test04/result')
    assert sim['program_sha256']==sha(program)
    ok=('dense','strip','mapfirst','delayed')
    assert sim['cases']['delayed']['service']['early_columns']==6
    cases=sim['cases']
    for key in ok:
        assert cases[key]['display_acks']==7 and cases[key]['image_sha256']==cases['dense']['image_sha256']
        assert cases[key]['service']['left_dma_B']==(8960 if key=='dense' else 384)
    faults={k:v['last_ack'] for k,v in cases.items() if k not in ok}
    assert len(faults)==10 and all(v.startswith('e4' if k=='stop' else 'e0') for k,v in faults.items())
    return dict(fit=fit,rom=rom,packed_sha256=sim['program_sha256'],negative=faults,
                mmio={k:cases[k]['service'] for k in ok},scope=sim['scope'])


def evidence():
    return dict(edition=1435,base=1434,arm=ARM.name,rtl=RTL.name,physical_1434=baseline(),
                target_shows_5500ms=165,target_gaps_over_60ms=0,hardware_1435=None,
                sender=sender(),receiver=board())


def verify():
    report=json.loads(REPORT.read_bytes())
    for mode in MODES:
        info=report['files'][mode]
        name=info['name']
        assert name==f'NES-1435-{mode.upper()}-SD-ROOT.zip'
        with ZipFile(PRIOR/'handoff'/name.replace('1435','1434')) as old, ZipFile(HANDOFF/name) as z:
            assert sha((HANDOFF/name).read_bytes())==info['sha256'] and not z.testzip()
            assert len(z.namelist())==len(set(z.namelist())) and set(z.namelist())==set(old.namelist())
            assert old.read('sd2snes/firmware.stm')==(BASE/mode/FIRMWARE).read_bytes()
            assert z.read('sd2snes/'+NAME)==(RTL/NAME).read_bytes()
            manifest=json.loads(z.read('manifest.json'))
            assert manifest['edition']==1435 and manifest['profile']==mode
            assert sum(f.startswith('nes-') for f in manifest['files'])==37
            assert {n[8:] for n in z.namelist() if n.startswith('sd2snes/') and z.read(n)!=old.read(n)}=={'firmware.stm',NAME}
            assert manifest['files']=={n[8:]:sha(z.read(n)) for n in z.namelist() if n.startswith('sd2snes/')}
            fw=z.read('sd2snes/firmware.stm')
            assert fw==(ARM/mode/FIRMWARE).read_bytes() and len(fw)<=212992 and fw[:4]==b'STM3'
            size,crc,inv=unpack_from('<III',fw,8)
            assert size+512==len(fw) and crc32(fw[512:])==crc==inv^0xffffffff
            assert (b'debug1435' in fw)==(mode=='debug') and b'debug1434' not in fw
            print('PASS',name,len(fw),info['sha256'])


def package():
    result=evidence()
    HANDOFF.mkdir(exist_ok=True)
    result['files']={}
    for mode in MODES:
        n,h=archive(mode,{NAME:(RTL/NAME).read_bytes()},edition=1435,previous=PRIOR,root=ARM,dest=HANDOFF,instructions=GUIDE)
        size=(ARM/mode/FIRMWARE).stat().st_size
        result['files'][mode]=dict(name=n,sha256=h,firmware_bytes=size,free=212992-size)
    (HANDOFF/'SHA256.txt').write_bytes(''.join(
        v['sha256']+'  '+v['name']+'\n' for v in result['files'].values()).encode())
    REPORT.write_bytes((json.dumps(result,indent=2)+'\n').encode())
    verify()


if __name__=='__main__':
    if sys.argv[1:]==['verify']:verify()
    elif not sys.argv[1:]:package()
    else:raise SystemExit('expected verify or no arguments')
