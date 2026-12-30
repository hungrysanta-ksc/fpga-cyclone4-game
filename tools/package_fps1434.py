# SPDX-License-Identifier: MIT
"""Require a matching CHR receipt decoder, M5U bitstream and verified ROM."""
import json
from struct import unpack_from
import sys
from zipfile import ZipFile
from zlib import crc32

from package_fps1427 import archive, FIRMWARE, sha
from prepare_boards1311 import REPO
from prepare_fps1434 import NAME, TREE, RTL, ARM, BASE, OUT, PRIOR, MODES
from pathlib import Path
from metrics_fps1433 import scan
from package_boards1311 import timing



HANDOFF=OUT/'handoff'
REPORT=REPO/'analysis/nes-fps1434.json'
GUIDE="""설정과 세이브를 백업해 두고 한 판본의 sd2snes 폴더 전체를 SD 루트에 덮어쓴 뒤 전원을 다시 켜세요.
1433에서 firmware.stm과 nes-m5u.bi3 두 파일이 변경됐습니다. 서로 다른 판본을 섞지 마세요. 원복 시 1433 두 파일을 함께 복구하세요.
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
        r=scan(Path.home()/'Downloads',suffix,slot,1433)
        assert r['show']['count']==r['final_ack']['count'] and r['stop_menu_ok']
        runs.append(dict(slot=slot,shows=r['show']['count'],fps=r['show']['fixed_window_fps'],
                         gaps_over_60ms=r['gaps_above_60ms']))
    assert [r['shows'] for r in runs]==[161,161,158]
    return runs


def sender():
    test,axis,abort,guards=map(load,['checks-prefix','axis','abort','guards'])
    firmware={m:sha((ARM/m/FIRMWARE).read_bytes()) for m in MODES}
    assert all(r['firmware']==firmware for r in (test,axis,abort,guards))
    assert test['same_debug_release'] and axis['same_debug_release']
    assert len(test['active'])==len(axis['wire'])==71 and test['controls']==2
    assert abort['cold_replay'] and guards['tests']['aborted_at']==12 and guards['tests']['recovered']
    slots=load('slots-prefix')
    trace=load('trace-prefix')
    assert slots['edition']==trace['edition']==1434 and slots['user_saves_unchanged']
    assert all(x['payloads_and_resume'] and not x['card_sectors_written'] for x in slots['arm'].values())
    assert trace['linked_restore'] and trace['mixed_identity_rejected'] and trace['invalid_commit_rejected']
    assert trace['neutral_did_not_trigger']
    lead=load('lead-test01/result')
    assert lead['program_sha256']==sha(bytes.fromhex((RTL/TREE/'sink-program.hex').read_text()))
    cases=list(lead['cases'].values())
    assert len(cases)==17 and all(x['display_acks']==7 for x in cases)
    assert all(x['image_sha256']==cases[0]['image_sha256'] for x in cases)
    samples={}
    for mode in MODES:
        for trial in ('motion','burst','prefix'):
            s=load(f'scroll-{trial}-{mode}')
            prior=json.loads((PRIOR/f'scroll-shared-{mode}.json').read_bytes())
            rows=[]
            for name,r in s.items():
                assert r['image_sha256']==prior[name]['image_sha256']
                assert r['warm_B']==prior[name]['warm_B']
                rows.extend(x for x in r['details'] if x[1]==28)
            early=18 if trial=='prefix' else 9
            assert len(rows)==19 and all(row[2]==early for row in rows)
            samples[trial]=early
    return dict(firmware=firmware,profiles=71,vertical_per_mode=test['per_mode_images'],
                horizontal_per_mode=71*len(axis['columns']),guards=guards['tests'],
                abort=abort['cut_rows'],selected=slots['selected'],rows_before_obj_finish=samples,
                client_cases=len(cases),physical_cpu=False,display_acks=sum(x['display_acks'] for x in cases),
                compared_pixels=sum(x['compared_pixels'] for x in cases))


def board():
    fit=load(RTL.name+'/verified')
    assert fit['image_sha256']==sha((RTL/NAME).read_bytes())
    assert fit['rbf_sha256']==sha((RTL/'fit/board.rbf').read_bytes())
    for k,v in timing(RTL/'fit').items():
        assert v==fit[k]
    assert (RTL/TREE/'nes_chr_snapshot.sv').read_bytes()==(RTL/'fit/inputs/nes_chr_snapshot.sv').read_bytes()
    phases=load(RTL.name+'/spi1414/result')
    leases=load(RTL.name+'/leases')
    assert len(phases['phases'])==16 and leases['receipts']==12 and leases['phases']==[1,2]
    return dict(fit=fit,leases=leases,spi_phases=16)


def evidence():
    pins=load('north')
    assert pins['1434']['frames']>=24
    tiles={}
    for key in ('pins10','north','directed'):
        cases=load(key)
        assert cases['firmware']=={m:sha((ARM/m/FIRMWARE).read_bytes()) for m in MODES}
        assert cases['1434']['warm_tile_B']<cases['1433']['warm_tile_B']
        assert cases['1433']['pixels']==cases['1434']['pixels']==cases['compat']['pixels']
        tiles[key]={variant:{k:v for k,v in case.items() if k!='tiles'} for variant,case in cases.items() if variant!="firmware"}
        tiles[key]['changed']=[[i,a,b] for i,(a,b) in enumerate(zip(
            cases['1433']['tiles'],cases['1434']['tiles'],strict=True)) if a!=b]
    dma={}
    for mode,folder in [('vram','dma01'),('vram_wram','dma02')]:
        rows=load(folder+'/result')['runs']
        assert len(rows)==19 and all(x['row_B']==1792 and x['column_us']<x['row_us'] for x in rows)
        dma[mode]=[dict(x,count=rows.count(x)) for i,x in enumerate(rows) if rows.index(x)==i]
    return dict(edition=1434,base=1433,arm=ARM.name,rtl=RTL.name,physical_1433=baseline(),
                target_shows_5500ms=165,target_gaps_over_60ms=0,hardware_1434=None,
                packed_direct_dma_shipped=False,forced_blank_mesen=dma,arm_test=sender(),
                tiles=tiles,tile_fields=['BG','OBJ','tile_B','E9_B'],board=board())


def verify():
    report=json.loads(REPORT.read_bytes())
    for mode in MODES:
        info=report['files'][mode]
        name=info['name']
        assert name==f'NES-1434-{mode.upper()}-SD-ROOT.zip'
        with ZipFile(PRIOR/'handoff'/name.replace('1434','1433')) as old, ZipFile(HANDOFF/name) as z:
            assert sha((HANDOFF/name).read_bytes())==info['sha256'] and not z.testzip()
            assert len(z.namelist())==len(set(z.namelist())) and set(z.namelist())==set(old.namelist())
            assert old.read('sd2snes/firmware.stm')==(BASE/mode/FIRMWARE).read_bytes()
            assert z.read('sd2snes/'+NAME)==(RTL/NAME).read_bytes()
            manifest=json.loads(z.read('manifest.json'))
            assert manifest['edition']==1434 and manifest['profile']==mode
            assert sum(f.startswith('nes-') for f in manifest['files'])==37
            assert {n[8:] for n in z.namelist() if n.startswith('sd2snes/') and z.read(n)!=old.read(n)}=={'firmware.stm',NAME}
            assert manifest['files']=={n[8:]:sha(z.read(n)) for n in z.namelist() if n.startswith('sd2snes/')}
            fw=z.read('sd2snes/firmware.stm')
            assert fw==(ARM/mode/FIRMWARE).read_bytes() and len(fw)<=212992 and fw[:4]==b'STM3'
            size,crc,inv=unpack_from('<III',fw,8)
            assert size+512==len(fw) and crc32(fw[512:])==crc==inv^0xffffffff
            assert (b'debug1434' in fw)==(mode=='debug') and b'debug1433' not in fw
            print('PASS',name,len(fw),info['sha256'])


def package():
    result=evidence()
    HANDOFF.mkdir(exist_ok=True)
    result['files']={}
    for mode in MODES:
        n,h=archive(mode,{NAME:(RTL/NAME).read_bytes()},edition=1434,previous=PRIOR,root=ARM,dest=HANDOFF,instructions=GUIDE)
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
