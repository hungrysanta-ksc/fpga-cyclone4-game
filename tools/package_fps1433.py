# SPDX-License-Identifier: MIT
"""Gate the common rolling maps and M5U early rows on the tested 1433 links."""
import json
from struct import unpack_from
import sys
from zipfile import ZipFile
from zlib import crc32

from package_fps1427 import archive, FIRMWARE, sha
from prepare_boards1311 import REPO
from prepare_fps1431 import NAME, TREE, RTL
from prepare_fps1433 import ARM, BASE, OUT, PRIOR, MODES, ACTIVE, WAVE, RETIRED



HANDOFF=OUT/'handoff'
REPORT=REPO/'analysis/nes-fps1433.json'
GUIDE="""설정과 세이브를 백업해 두고 한 판본의 sd2snes 폴더 전체를 SD 루트에 덮어쓴 뒤 전원을 다시 켜세요.
1432에서 firmware.stm만 변경했습니다. 이전 판으로 복구할 때는 같은 종류의 1432를 사용하세요.
Dragon Quest IV (K1.2).nes에서 매번 게임을 새로 실행하고 L+R로 한 슬롯만 불러오세요.
이무르 마을에서 방향키를 떼고 1초 기다리세요. 슬롯 1은 왼쪽 약 5초 후 아래로 한 번, 슬롯 2는 위로 약 3초 후 오른쪽으로 두 회차 진행하세요.
최초 방향키 입력부터 5.5초를 집계합니다. 한 회차마다 7초 이상 이동하고 L+R → EXIT TO MENU로 나오세요.
디버그판은 회차별로 frame, stop, game-last, progress 파일을 함께 보관하세요. 이동 계측은 드퀘4 한글판 전용입니다.
다른 게임에서는 상하·좌우 전환, 대화창과 상태창, 화면 경계, 물결 효과, 퀵로드 후 배경 잔상 여부를 확인하세요.
천지를 먹다 2, FF3, 캐슬바니아 3 미국판, 젤다 1과 2를 추천합니다. 기존 슬롯에 덮어쓰지 마세요.
ROM, 세이브, 개인 설정은 포함하지 않습니다."""


def load(name):
    return json.loads((OUT/(name+'.json')).read_bytes())


def evidence():
    physical=load('metrics')
    runs=physical['physical_1432']
    assert [r['show']['count'] for r in runs]==[159,161,162]
    assert all(r['stop_menu_ok'] and r['show']['count']==r['final_ack']['count'] for r in runs)
    spikes=[gap for r in runs for gap in r['gaps_above_60ms']]
    assert len(spikes)==9 and all((gap['from_rows'],gap['to_rows'])==(0,28) for gap in spikes)
    inv=load('inventory-shared')
    links=load('routes-shared')
    test=load('checks-shared')
    axis=load('axis')
    abort=load('abort')
    active={f'{b:02x}' for b in ACTIVE}
    assert active==set(inv['active'])==set(test['active'])==set(axis['wire'])
    assert len(active)==71 and len(set(inv['active'].values()))==37
    assert set(inv['retired'])=={f'{b:02x}' for b in RETIRED}
    assert all(inv['active'][r['board']]==r['image'] for r in links['matching_routes'].values())
    assert test['same_debug_release'] and axis['same_debug_release'] and abort['cold_replay']
    assert all(test['active'][f'{b:02x}']['last_line_wave_unchanged'] for b in WAVE)
    assert all({'exception','raw','backdrop'}<=set(q['fallback_vs_1432']) for q in test['active'].values())
    scenes=load('scenes-shared')
    assert scenes['debug_equals_release'] and scenes['variant']==ARM.name
    assert scenes['unique_captures']==11 and scenes['compared_frames_per_link']==270
    scene_totals=scenes['totals_after_two_cold']
    for axis_totals in scene_totals.values():
        for pair in axis_totals.values():
            assert all(a<=b for a,b in zip(pair['1433'],pair['1432'],strict=True))
    deltas={}
    for key,row in scenes['runs']['1433'].items():
        deltas[key]={}
        for name,current in row['runs'].items():
            base=scenes['runs']['1432'][key]['runs'][name]
            assert current['pixels_cgram_sha256']==base['pixels_cgram_sha256']
            if name=='capture':
                assert row['raw_lines'] and base==current
            assert current['warm_map_bytes']<=base['warm_map_bytes']
            deltas[key][name]=[base['warm_map_bytes'],current['warm_map_bytes']]
    assert deltas['tenchi2_ko_091_early']['vertical']==[0,0]
    scroll=load('scroll-shared')
    maps={}
    for variant,cases in scroll.items():
        maps[variant]={}
        for name,r in cases.items():
            base=scroll['1432'][name]
            assert r['image_sha256']==base['image_sha256']
            maps[variant][name]=[r['frames'],r['warm_B'],r['warm_packets'],r['warm_early_rows']]
    assert scroll['shared']==scroll['whole'] and maps['shared']['turn'][1]==18815
    assert maps['shared']['left'][3]>maps['1432']['left'][3]
    assert maps['shared']['turn'][3]>maps['1432']['turn'][3]
    for mode in MODES:
        image=sha((ARM/mode/FIRMWARE).read_bytes())
        assert image==test['firmware'][mode]==axis['firmware'][mode]==abort['firmware'][mode]
        assert image==inv['checks']['1433'][mode]['firmware_sha256']==links['checks']['1433'][mode]['firmware_sha256']
        assert abort['cut_rows'][mode]==dict(prefix=3,stop=28,identity=28)
        assert load('scroll-shared-'+mode)==scroll['shared']
        for version,root in [('1432',BASE),('1433',ARM)]:
            assert sha((root/mode/'link/src/obj-nes-100/sd2snes.elf').read_bytes())==scenes['links'][version+'-'+mode]
        with ZipFile(PRIOR/'handoff'/f'NES-1432-{mode.upper()}-SD-ROOT.zip') as z:
            assert set(inv['active'].values())=={n[8:] for n in z.namelist() if n.startswith('sd2snes/nes-')}
    lead=load('lead-test01/result')
    assert lead['program_sha256']==sha(bytes.fromhex((RTL/TREE/'sink-program.hex').read_text()))
    clients=list(lead['cases'].values())
    assert len(clients)==9 and all(x['display_acks']==7 and x['image_sha256']==clients[0]['image_sha256'] for x in clients)
    slots=load('slots-shared')
    trace=load('trace-shared')
    assert slots['edition']==trace['edition']==1433 and slots['user_saves_unchanged']
    assert all(x['payloads_and_resume'] and not x['card_sectors_written'] for x in slots['arm'].values())
    assert trace['linked_restore'] and trace['mixed_identity_rejected'] and trace['invalid_commit_rejected'] and trace['neutral_did_not_trigger']
    runs_summary=[{k:r[k] for k in ('identity','show','shortfall','dirty_rows_histogram',
                  'first_direction_transition','incoming_28_rows_ms','incoming_other_rows_ms',
                  'gaps_above_60ms','stop_menu_ok')} for r in runs]
    return dict(edition=1433,base=1432,trial=ARM.name,hardware_fps_1433=None,
                measured_1432=runs_summary,slot1_1431=physical['slot1_1431'],target_shows_in_5500ms=165,
                inventory=inv,routes=links,firmware=test['firmware'],active_tests=dict(
                    profiles=len(active),vertical_and_split_frames_per_mode=test['per_mode_images'],
                    x_wrap_frames_per_mode=len(active)*len(axis['columns']),x_columns=axis['columns'],
                    stop_and_identity_per_profile=True,wave_last_line_boards=sorted(WAVE),both_modes_match=True),
                compatibility=test['restore_1432_1433_both_ways'],slots=slots,abort=abort,
                m5u_client=dict(program=lead['program_sha256'],scope=lead['scope'],cases=len(clients),
                                packets=sum(r['packets'] for r in clients),display_acks=sum(r['display_acks'] for r in clients),
                                compared_pixels=sum(r['compared_pixels'] for r in clients)),
                dq4_columns=['frames','warm_map_B','warm_packets','warm_rows_before_finish_obj'],
                dq4_directed=maps,series_map_B_1432_1433=deltas,
                folded_trial_discarded=load('scenes-whole')['runs']['1433']['tenchi2_ko_091_early']['runs']['vertical']['warm_map_bytes'],
                scene_evidence={k:v for k,v in scenes.items() if k not in ('runs','steps')},
                proof_sha256={key:sha((OUT/(key+'.json')).read_bytes()) for key in (
                    'axis','checks-shared','abort','scenes-shared','scroll-shared','trace-shared','lead-test01/result')})


def verify():
    report=json.loads(REPORT.read_bytes())
    for mode in MODES:
        info=report['files'][mode]
        name=info['name']
        assert name==f'NES-1433-{mode.upper()}-SD-ROOT.zip'
        with ZipFile(PRIOR/'handoff'/name.replace('1433','1432')) as old, ZipFile(HANDOFF/name) as z:
            assert sha((HANDOFF/name).read_bytes())==info['sha256'] and not z.testzip()
            assert len(z.namelist())==len(set(z.namelist())) and set(z.namelist())==set(old.namelist())
            assert old.read('sd2snes/firmware.stm')==(BASE/mode/FIRMWARE).read_bytes()
            assert z.read('sd2snes/'+NAME)==(RTL/NAME).read_bytes()
            manifest=json.loads(z.read('manifest.json'))
            assert manifest['edition']==1433 and manifest['profile']==mode
            assert sum(f.startswith('nes-') for f in manifest['files'])==37
            assert {n[8:] for n in z.namelist() if n.startswith('sd2snes/') and z.read(n)!=old.read(n)}=={'firmware.stm'}
            assert manifest['files']=={n[8:]:sha(z.read(n)) for n in z.namelist() if n.startswith('sd2snes/')}
            fw=z.read('sd2snes/firmware.stm')
            assert fw==(ARM/mode/FIRMWARE).read_bytes() and len(fw)<=212992 and fw[:4]==b'STM3'
            size,crc,inv=unpack_from('<III',fw,8)
            assert size+512==len(fw) and crc32(fw[512:])==crc==inv^0xffffffff
            assert (b'debug1433' in fw)==(mode=='debug') and b'debug1432' not in fw
            print('PASS',name,len(fw),info['sha256'])


def package():
    result=evidence()
    HANDOFF.mkdir(exist_ok=True)
    result['files']={}
    for mode in MODES:
        n,h=archive(mode,{},edition=1433,previous=PRIOR,root=ARM,dest=HANDOFF,instructions=GUIDE)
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
