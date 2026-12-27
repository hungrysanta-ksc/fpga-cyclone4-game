# SPDX-License-Identifier: MIT
"""Package only the tested M5U row-placement change, plus the debug recorder."""
import json
from struct import unpack_from
import sys
from zipfile import ZipFile
from zlib import crc32

from metrics_fps1431 import DEFAULT_INPUT, measure
from package_fps1427 import archive, FIRMWARE, inputs, sha
from prepare_boards1311 import REPO
from prepare_fps1431 import NAME, TREE, RTL
from prepare_fps1432 import ARM, BASE, OUT, PRIOR, MODES
from test_fps1432 import COUNT, ROOT


HANDOFF=OUT/'handoff'
REPORT=REPO/'analysis/nes-fps1432.json'
GUIDE="""세이브와 설정을 백업하고 사용할 한 판본의 sd2snes 폴더 전체를 SD 루트에 덮어쓴 뒤 전원을 다시 켜세요.
1431에서 firmware.stm만 변경했습니다. 원복할 때는 1431의 같은 판본을 사용하세요.
Dragon Quest IV (K1.2).nes를 실행하고 L+R 메뉴에서 슬롯 2를 불러오세요. 저장은 하지 마세요.
이무르 마을에서 방향키를 떼고 1초 기다렸다 위로 출발해 지난번과 같은 지점에서 오른쪽으로 꺾으세요.
첫 방향키 입력부터 5.5초간 집계합니다. 7초 이상 이동한 후 L+R → EXIT TO MENU로 종료하세요.
디버그판에서 슬롯 2를 두 번, 슬롯 1을 한 번 비교해 주세요. 매번 게임을 새로 실행한 뒤 한 슬롯만 불러오세요.
슬롯 1에서는 왼쪽으로 약 4.5초 이동한 뒤 아래로 꺾으세요. 각 회차의 frame, stop, game-last, progress를 함께 보관하세요.
배포판에서는 우회전 중 배경 이음새와 잔상, 대화창, L+R 메뉴 복귀를 확인하세요.
ROM과 세이브는 포함하지 않습니다."""


def load(name):
    return json.loads((OUT/(name+'.json')).read_bytes())


def evidence():
    sessions=load('metrics')
    first,second=sessions['sessions']
    assert first['movement']['show']['count']==159 and second['movement'] is None
    old=measure(DEFAULT_INPUT.read_bytes())
    assert old['show']['count']==85 and old['identity']==first['movement']['identity']
    gates={}
    for tag in ('-1431',''):
        saves=load('slots'+tag)
        trace=load('trace'+tag)
        assert saves['user_saves_unchanged'] and saves['selected']=={'1':'1b','2':'2a'}
        assert saves['banks']['2a']==second['matched_save']
        assert all(trace[k] for k in ('mixed_identity_rejected','invalid_commit_rejected','neutral_did_not_trigger'))
        gate=saves['arm']['debug']['armed_slot_by_restore']
        assert gate=={str(i):1 if i==1 else 0 if tag else i for i in range(1,5)}
        assert (trace['slots']['2']['queries']==0)==bool(tag)
        gates[str(saves['edition'])]=dict(armed_after_load=gate,
            recorder_receipts_modeled=True,slot2_queries=trace['slots']['2']['queries'])
    checks=load('checks')
    assert checks['unchanged_profiles']==71 and checks['debug_release_match'] and checks['saved_states_both_ways']
    assert all(checks[key]['menu'] and checks[key]['wrong_id_rejected'] for key in ('dqk','dq337'))
    assert inputs(RTL/TREE)==inputs(ROOT/TREE)==inputs(RTL/'fit/inputs')
    for key in ['dqk']+[f'replay-1338-imur{i:02d}' for i in range(COUNT)]:
        log=(ROOT/(key+'-vsim.log')).read_bytes()
        assert b'# PASS ' in log and b'# Errors: 0,' in log
    actual,directed=load('actual'),load('directed')
    for group in (actual,directed):
        assert group['debug_equals_release']
        for key,ref in group['runs']['1431'].items():
            assert all(v[key]['pixels_sha256']==ref['pixels_sha256'] for v in group['runs'].values())
    north=actual['runs']['motion']['north']
    assert north==actual['runs']['1431']['north'] and north['frames']==COUNT==10
    assert {row[5] for row in north['trace']}=={34,36}
    assert all(not row[0] for row in north['trace'][2:])
    maps={k:{trial:r[k]['warm_map_bytes'] for trial,r in directed['runs'].items()}
          for k in directed['runs']['1431']}
    assert maps['slot2_up_turn']['motion']<maps['slot2_up_turn']['1431']
    assert maps['left']['motion']==maps['left']['1431']
    columns=load('column/test04/result')
    oam=load('oam/test01/result')
    assert columns['program_sha256']==oam['program_sha256']==sha(bytes.fromhex((RTL/TREE/'sink-program.hex').read_text()))
    assert len(columns['cases'])==14 and len(oam['cases'])==4
    repeats={}
    for k,case in oam['cases'].items():
        assert case['image_sha256']==oam['cases']['literal']['image_sha256']
        assert case['display_acks']==oam['cases']['literal']['display_acks']
        if k!='literal':
            cost=[round(row['extra_busy_ticks']*1000/oam['master_hz'],6) for row in case['service']]
            repeats[k]=dict(saved_E1_B=case['service'][0]['saved_E1_B'],extra_busy_ms=[min(cost),max(cost)])
    return dict(edition=1432,base=1431,trial=ARM.name,target_shows_in_5500ms=165,hardware_fps_1432=None,
                measured_1431=sessions,slot1_1428=old['show'],recorder=gates,
                selected_banks=saves['selected'],restore_checks=saves['arm'],routes=checks,
                unchanged_M5U=True,slot2_captured=dict(input='up 4, right 6',pixels_checked=57344*COUNT,**north),
                trace_columns=actual['columns'],slot2_directed=dict(
                    scope='Rotated saved map and raster hints. Excludes two cold banks. Not a timed game run.',
                    before=directed['runs']['1431']['slot2_up_turn'],after=directed['runs']['motion']['slot2_up_turn']),
                directed_map_wire_B=maps,alternatives_not_shipped=dict(
                    scope=oam['scope'],client_sha256=oam['program_sha256'],OAM=repeats,
                    column=[v['full'] for v in columns['comparison']]))


def verify():
    report=json.loads(REPORT.read_bytes())
    for mode in MODES:
        info=report['files'][mode]
        name=info['name']
        assert name==f'NES-1432-{mode.upper()}-SD-ROOT.zip'
        with ZipFile(PRIOR/'handoff'/name.replace('1432','1431')) as old, ZipFile(HANDOFF/name) as z:
            assert sha((HANDOFF/name).read_bytes())==info['sha256'] and not z.testzip()
            assert len(z.namelist())==len(set(z.namelist())) and set(z.namelist())==set(old.namelist())
            assert old.read('sd2snes/firmware.stm')==(BASE/mode/FIRMWARE).read_bytes()
            assert z.read('sd2snes/'+NAME)==(RTL/NAME).read_bytes()
            manifest=json.loads(z.read('manifest.json'))
            assert manifest['edition']==1432 and manifest['profile']==mode
            assert sum(f.startswith('nes-') for f in manifest['files'])==37
            assert {n[8:] for n in z.namelist() if n.startswith('sd2snes/') and z.read(n)!=old.read(n)}=={'firmware.stm'}
            assert manifest['files']=={n[8:]:sha(z.read(n)) for n in z.namelist() if n.startswith('sd2snes/')}
            fw=z.read('sd2snes/firmware.stm')
            assert fw==(ARM/mode/FIRMWARE).read_bytes() and len(fw)<=212992 and fw[:4]==b'STM3'
            size,crc,inv=unpack_from('<III',fw,8)
            assert size+512==len(fw) and crc32(fw[512:])==crc==inv^0xffffffff
            assert (b'debug1432' in fw)==(mode=='debug') and b'debug1431' not in fw
            print('PASS',name,len(fw),info['sha256'])


def package():
    result=evidence()
    HANDOFF.mkdir(exist_ok=True)
    result['files']={}
    for mode in MODES:
        n,h=archive(mode,{},edition=1432,previous=PRIOR,root=ARM,dest=HANDOFF,instructions=GUIDE)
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
