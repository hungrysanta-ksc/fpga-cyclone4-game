# SPDX-License-Identifier: MIT
"""Bind the tested M5U and both firmware images to the two 1430 SD roots."""
import json
from pathlib import Path
from struct import unpack_from
import sys
from zipfile import ZipFile
from zlib import crc32

from check_tenchi1071 import inspect_plans
from metrics_fps1431 import DEFAULT_INPUT, measure, self_test
from package_fps1427 import archive, FIRMWARE, inputs, paths, ports, sha
from nes_cf68_pair_preflight import decode
from plan_cart1106 import execute, fields
from play_boards1338 import CARTS, CAP, GAMES
from prepare_boards1311 import REPO
from prepare_fps1431 import ARM, BASE, OUT, OLD, RTL, TREE, NAME, PRIOR, MODES
from slots_fps1431 import ROM_CRC, verify_bank
from test_cart1102 import seed

HANDOFF=OUT/'handoff'
REPORT=REPO/'analysis/nes-fps1431.json'
GUIDE="""기존 세이브와 설정을 백업하고 선택한 판본의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요.
1430에서 firmware.stm과 nes-m5u.bi3가 바뀌었습니다. 판본을 섞지 말고 전원을 다시 켜세요.
Dragon Quest IV (K1.2).nes 실행 후 L+R 메뉴에서 슬롯 1을 불러오세요. 슬롯 1은 덮어쓰지 마세요.
이무르 마을이 보이면 방향키를 떼고 1초 기다린 뒤 왼쪽으로 약 4.6초, 이어 아래로 1초 이상 이동하세요.
첫 방향 입력부터 5.5초를 집계합니다. 입력 시작 후 7초 이상 지나서 L+R → EXIT TO MENU로 종료하세요.
디버그판에서 같은 순서로 3회 실행하고 각 회차의 frame, stop, game-last, progress 로그를 보관하세요.
재시험은 게임을 새로 실행해 슬롯을 다시 불러오세요. 저장이 필요하면 빈 슬롯을 사용하세요.
배포판에서는 이동과 대화, 화면 깨짐이나 정지, 메뉴 복귀를 확인하세요.
원복 시 같은 판본의 1430 sd2snes 폴더 전체를 복원하세요. ROM이나 세이브는 포함되지 않습니다."""


def load(f):
    return json.loads(f.read_bytes())


def passed(name,token):
    text=(RTL/(name+'-vsim.log')).read_text(errors='replace')
    assert '# PASS '+token in text and '# Errors: 0,' in text, name


def scene(key):
    if key=='dqk':
        raw=(Path.home()/'Downloads/9ac62bb9-100000-1b-Dragon Que.nsv').read_bytes()
        assert verify_bank('1b',raw)['payload_crc32']=='124ab03d'
        state=raw[36:]
        game=('m5',ROM_CRC)
    else:
        state=seed('dq337',OUT=CAP)
        game=GAMES['dq3']
    pixels=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,(RTL/(key+'-pins.txt')).read_bytes().splitlines())
                 if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    pattern=state[1800:9992]
    assert len(pattern)==8192
    data=fields(key,OUT=RTL,edition=1338)
    reports=[]
    for trial in (BASE,ARM):
        for mode in MODES:
            proof=inspect_plans({key:pixels},pattern,explicit_alt=True)
            item=execute(trial,mode,key,data,CARTS=CARTS,GAMES={key:game},inspect_frame=proof)
            assert item['valid'] and item['plans'] and item['reconstructed_pixels']==57344
            reports.append(item)
    assert all(v==reports[0] for v in reports)
    print('ARM pixel replay',key,reports[0],flush=True)
    return reports[0]


def board():
    ref=inputs(OLD/'fit/inputs')
    now=inputs(RTL/TREE)
    assert now==inputs(RTL/'fit/inputs') and ref.keys()==now.keys()
    changed={f for f in ref if ref[f]!=now[f]}
    assert changed=={'nes_live_joint.sv','nes_chr_snapshot.sv'}
    assert ports(OLD/'fit')==ports(RTL/'fit') and paths(OLD/'fit')==paths(RTL/'fit')
    result=load(RTL/'verified.json')
    blob=(RTL/NAME).read_bytes()
    assert sha(blob)==result['image_sha256'] and decode(blob)==(RTL/'fit/board.rbf').read_bytes()
    assert result['min_slack_ns']>=0 and result['STA_checks']==57
    spi=load(RTL/'spi1414/result.json')
    assert spi['board']==TREE and len(spi['phases'])==16
    for f,digest in spi['sources'].items():
        src=REPO/'tests/nes-functional'/f if f.endswith('_tb.sv') else RTL/TREE/f
        assert sha(src.read_bytes())==digest
    for case in ('dirty','steady'):
        for phase in (1,2):
            for early in (0,1):
                passed(f'{case}-{early}-{phase}',f'm5u1431 early={early} phase={phase} drain owner wrap cold')
    for key in ('dqk','dq337'):
        passed(key,'SAVE STOP cold LOAD 64 fetches 61440 pixels')
        passed('replay-1338-'+key,'replay')
        passed(key+'-checkpoint','cart SPI 2785 words each way, identity, CRC, echo, STOP, SAFE, resume')
    assert 'SCENE first instruction=01eee024' in (RTL/'dqk-vsim.log').read_text(errors='replace')
    return dict(fit=result,changed=sorted(changed),unconstrained_counts_match=True,spi=spi,
                lease_cases=8,slot1_jsr_target_checked=True,checkpoint_roundtrips=2)


def evidence():
    original=measure(DEFAULT_INPUT.read_bytes())
    assert original==load(OUT/'prior.json')['runs'][0]
    assert original['show']['count']==original['final_ack']['count']==85
    assert load(OUT/'slots.json')==load(OUT/'slots-base.json')
    assert load(OUT/'slots.json')['selected_slot_1']=='1b'
    assert load(ARM/'interchange.json')==['dqk','dq337']
    assert load(OUT/'trace.json')['invalid_commit_rejected']
    pictures=load(OUT/'pixels.json')
    assert set(pictures)=={'dqk','dq337'} and not any(p['reconstructed_mismatches'] for p in pictures.values())
    assert load(ARM/'debug.json')==load(ARM/'release.json')
    rates=load(ARM/'debug.json')
    assert {k for k,v in rates.items() if any(a!=b for a,b in v.values())}=={'84','b5'}
    return dict(edition=1431,base=1430,hardware_1428=original,hardware_1430=None,hardware_1431=None,
                target_shows=165,scope='First directional input after slot 1, [0,5500) ms. Guard records excluded from FPS.',
                decoder=self_test(),slots=load(OUT/'slots.json'),interchange=['1430 to 1431','1431 to 1430'],
                menu={k:load(ARM/(k+'.json')) for k in ('dqk','dq337')},
                clocks_hz_1430_1431=rates['84'],clocks_boards=len(rates),fpga=board(),
                modeled_recorder=load(OUT/'trace.json'),pixel_replay_1430_1431=pictures)


def verify():
    report=load(REPORT)
    for mode in MODES:
        info=report['files'][mode]
        name=info['name']
        assert name==f'NES-1431-{mode.upper()}-SD-ROOT.zip'
        with ZipFile(PRIOR/'handoff'/name.replace('1431','1430')) as old, ZipFile(HANDOFF/name) as z:
            assert sha((HANDOFF/name).read_bytes())==info['sha256'] and not z.testzip()
            assert len(z.namelist())==len(set(z.namelist())) and set(z.namelist())==set(old.namelist())
            assert old.read('sd2snes/'+NAME)==(OLD/NAME).read_bytes()
            assert old.read('sd2snes/firmware.stm')==(BASE/mode/FIRMWARE).read_bytes()
            assert z.read('sd2snes/'+NAME)==(RTL/NAME).read_bytes()
            manifest=json.loads(z.read('manifest.json'))
            assert manifest['edition']==1431 and manifest['profile']==mode
            assert sum(f.startswith('nes-') for f in manifest['files'])==37
            assert {n[8:] for n in z.namelist() if n.startswith('sd2snes/') and z.read(n)!=old.read(n)}=={NAME,'firmware.stm'}
            assert manifest['files']=={n[8:]:sha(z.read(n)) for n in z.namelist() if n.startswith('sd2snes/')}
            fw=z.read('sd2snes/firmware.stm')
            assert fw==(ARM/mode/FIRMWARE).read_bytes() and len(fw)<=212992 and fw[:4]==b'STM3'
            size,crc,inv=unpack_from('<III',fw,8)
            assert size+512==len(fw) and crc32(fw[512:])==crc==inv^0xffffffff
            assert (b'debug1431' in fw)==(mode=='debug') and b'debug1430' not in fw
            print('PASS',name,len(fw),info['sha256'])


def package():
    result=evidence()
    HANDOFF.mkdir(exist_ok=True)
    result['files']={}
    for mode in MODES:
        n,h=archive(mode,{NAME:(RTL/NAME).read_bytes()},edition=1431,previous=PRIOR,
                    root=ARM,dest=HANDOFF,instructions=GUIDE)
        size=(ARM/mode/FIRMWARE).stat().st_size
        result['files'][mode]=dict(name=n,sha256=h,firmware_bytes=size,free=212992-size)
    (HANDOFF/'SHA256.txt').write_bytes(''.join(
        v['sha256']+'  '+v['name']+'\n' for v in result['files'].values()).encode())
    REPORT.write_bytes((json.dumps(result,indent=2)+'\n').encode())
    verify()


if __name__=='__main__':
    if sys.argv[1:]==['verify']:verify()
    elif sys.argv[1:]==['pixels']:
        result={k:scene(k) for k in ('dq337','dqk')}
        (OUT/'pixels.json').write_bytes(json.dumps(result,indent=2).encode())
    elif not sys.argv[1:]:package()
    else:raise SystemExit('expected pixels or verify')
