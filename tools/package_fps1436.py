# SPDX-License-Identifier: MIT
"""Bind the direct DMA receiver to the sender, placement and game regressions."""
import json
from struct import unpack_from
import sys
from zipfile import ZipFile
from zlib import crc32

from package_fps1427 import archive, FIRMWARE, sha
from prepare_boards1311 import REPO
from prepare_fps1436 import ARM, BASE, MODES, ACTIVE, IDS
from rom_fps1436 import IMAGES, OUT, PRIOR, RTL
from prepare_fps1435 import NAME, TREE
from pathlib import Path
from metrics_fps1433 import scan
from package_boards1311 import decode



HANDOFF=OUT/'handoff'
REPORT=REPO/'analysis/nes-fps1436.json'
GUIDE="""설정과 세이브를 백업해 두고 한 판본의 sd2snes 폴더 전체를 SD 루트에 덮어쓴 뒤 전원을 다시 켜세요.
1435에서 firmware.stm과 nes-{sxu,mdu,sh2u,x5u,fk,m5a,n19r}.bi3 7개가 바뀌었습니다. 판본을 섞지 마세요. 원복할 때도 이전 묶음 전체를 복구하세요.
Dragon Quest IV (K1.2).nes에서 매번 게임을 새로 실행하고 L+R로 한 슬롯만 불러오세요.
이무르 마을에서 방향키를 떼고 1초 기다리세요. 슬롯 1은 왼쪽 약 5초 후 아래로 한 번, 슬롯 2는 위로 약 3초 후 오른쪽으로 두 회차 진행하세요.
최초 방향키 입력부터 5.5초를 집계합니다. 한 회차마다 7초 이상 이동하고 L+R → EXIT TO MENU로 나오세요.
디버그판은 회차별로 frame, stop, game-last, progress 파일을 함께 보관하세요. 이동 계측은 드퀘4 한글판 전용입니다.
다른 게임에서는 상하·좌우 전환, 대화창과 상태창, 화면 경계, 물결 효과, 퀵로드 후 배경 잔상 여부를 확인하세요.
다른 보드는 세로 이동 직후 가로로 꺾는 지점을 우선 확인하세요. 기존 슬롯에 덮어쓰지 마세요.
ROM, 세이브, 개인 설정은 포함하지 않습니다."""


def load(name):
    return json.loads((OUT/(name+'.json')).read_bytes())


def baseline():
    runs=[]
    for suffix,slot in [('',1),(' (1)',2),(' (2)',2)]:
        r=scan(Path.home()/'Downloads',suffix,slot,1435)
        assert r['show']['count']==r['final_ack']['count'] and r['stop_menu_ok']
        runs.append(dict(slot=slot,shows=r['show']['count'],fps=r['show']['fixed_window_fps'],
                         max_ms=r['show']['gap_ms']['max'],intervals=r['show']['estimated_vblank_intervals'],
                         output_B=r['traffic_dq41']['spi']['E1']['bytes'],gaps_over_60ms=r['gaps_above_60ms']))
    assert [r['shows'] for r in runs]==[158,159,160]
    return runs


def sender(arm=ARM, out=OUT, edition=1436):
    def sample(name):
        return json.loads((out/(name+'.json')).read_bytes())
    test,axis,abort=map(sample,['checks-'+arm.name,'axis','abort'])
    firmware={m:sha((arm/m/FIRMWARE).read_bytes()) for m in MODES}
    assert all(r['firmware']==firmware for r in (test,axis,abort))
    assert test['same_debug_release'] and axis['same_debug_release']
    assert len(test['active'])==len(axis['wire'])==71 and test['controls']==2
    assert abort['cold_replay'] and abort['cut_rows']['debug']==dict(prefix=32,stop=32,identity=32)
    slots=json.loads((out/'slots.log').read_bytes())
    trace=json.loads((out/'trace.log').read_bytes())
    assert slots['edition']==trace['edition']==edition and slots['user_saves_unchanged']
    assert all(x['payloads_and_resume'] and not x['card_sectors_written'] for x in slots['arm'].values())
    assert trace['linked_restore'] and trace['mixed_identity_rejected'] and trace['invalid_commit_rejected']
    assert trace['neutral_did_not_trigger']
    pairs=sample('pairs')
    assert set(pairs)=={f'{b:02x}' for b in IDS}
    for phases in pairs.values():
        assert len(phases)==2
        for i,x in enumerate(phases):
            assert x['pixels']==pairs['84'][i]['pixels']
            assert x['map_bytes'][6-i:8-i]==[91,91]
            assert all(n in (1982,2001) for n in x['map_bytes'][9-i:11-i])
    turn=sample('turn')
    assert turn['1434']['pixels']==turn[str(edition)]['pixels']
    assert turn[str(edition)]['events'][1:3]==['0xe9','E1.10-2']
    results={}
    for mode in MODES:
        prior=json.loads((PRIOR.parent/'nes-window1434'/f'scroll-prefix-{mode}.json').read_bytes())
        current=sample('scroll-'+arm.name+'-'+mode)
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
                scroll=results['debug'],turn=sample('turn'),faults=abort['cut_rows'],
                cold_replay=abort['cold_replay'],restored=slots['arm'],phases=pairs,routes={f'{b:02x}':ACTIVE[f'{b:02x}'] for b in IDS})


def updates():
    return {f'nes-{k}.bi3':(OUT/k/f'nes-{k}.bi3').read_bytes() for k in IMAGES}


def board():
    prior=json.loads((PRIOR/'column/test04/result.json').read_bytes())
    receiver=sha(bytes.fromhex((RTL/TREE/'sink-program.hex').read_text()))
    assert prior['program_sha256']==receiver
    assert prior['cases']['delayed']['service']['early_columns']==6
    files=updates()
    info={}
    for tree in (*IMAGES,TREE):
        prog=load('loader-'+tree)
        image=files[f'nes-{tree}.bi3'] if tree in IMAGES else (RTL/NAME).read_bytes()
        assert prog['passed'] and prog['image_sha256']==sha(image)
        assert prog['rbf_sha256']==sha(decode(image))
        if tree in IMAGES:
            fit=load(tree+'/checked')
            assert fit['base']==IMAGES[tree] and fit['image']==sha(image) and fit['receiver']==receiver
            assert fit['after']==prog['rbf_sha256'] and fit['STA_checks']==57 and fit['min_slack_ns']>0
            info[tree]=fit
    return dict(reused_program_sha256=receiver,rom_only=info,modelled_programmer=len(info)+1)


def evidence():
    return dict(edition=1436,base=1435,arm=ARM.name,rtl=RTL.name,physical_1435=baseline(),
                target_shows_5500ms=165,target_gaps_over_60ms=0,hardware_1436=None,
                sender=sender(),receiver=board())


def verify():
    report=json.loads(REPORT.read_bytes())
    for mode in MODES:
        info=report['files'][mode]
        name=info['name']
        assert name==f'NES-1436-{mode.upper()}-SD-ROOT.zip'
        with ZipFile(PRIOR/'handoff'/name.replace('1436','1435')) as old, ZipFile(HANDOFF/name) as z:
            assert sha((HANDOFF/name).read_bytes())==info['sha256'] and not z.testzip()
            assert len(z.namelist())==len(set(z.namelist())) and set(z.namelist())==set(old.namelist())
            assert old.read('sd2snes/firmware.stm')==(BASE/mode/FIRMWARE).read_bytes()
            assert z.read('sd2snes/'+NAME)==(RTL/NAME).read_bytes()
            for filename,data in updates().items():
                assert z.read('sd2snes/'+filename)==data
            manifest=json.loads(z.read('manifest.json'))
            assert manifest['edition']==1436 and manifest['profile']==mode
            assert sum(f.startswith('nes-') for f in manifest['files'])==37
            assert {n[8:] for n in z.namelist() if n.startswith('sd2snes/') and z.read(n)!=old.read(n)}=={'firmware.stm',*updates()}
            assert manifest['files']=={n[8:]:sha(z.read(n)) for n in z.namelist() if n.startswith('sd2snes/')}
            fw=z.read('sd2snes/firmware.stm')
            assert fw==(ARM/mode/FIRMWARE).read_bytes() and len(fw)<=212992 and fw[:4]==b'STM3'
            size,crc,inv=unpack_from('<III',fw,8)
            assert size+512==len(fw) and crc32(fw[512:])==crc==inv^0xffffffff
            assert (b'debug1436' in fw)==(mode=='debug') and b'debug1435' not in fw
            print('PASS',name,len(fw),info['sha256'])


def package():
    result=evidence()
    HANDOFF.mkdir(exist_ok=True)
    result['files']={}
    for mode in MODES:
        n,h=archive(mode,updates(),edition=1436,previous=PRIOR,root=ARM,dest=HANDOFF,instructions=GUIDE)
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
