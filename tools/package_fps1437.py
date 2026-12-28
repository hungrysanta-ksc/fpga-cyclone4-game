# SPDX-License-Identifier: MIT
"""Bind the ARM scheduler and packed SNES comparison to both firmware archives."""
import json
from statistics import mean
from struct import unpack_from
import sys
from zipfile import ZipFile
from zlib import crc32

from prepare_boards1311 import REPO
from prepare_fps1437 import ARM, BASE, MODES, IDS, OUT, PRIOR
from package_fps1427 import archive, FIRMWARE, sha
from package_fps1436 import sender, GUIDE as PREVIOUS
from column_fps1435 import MASTER, PROGRAM

HANDOFF=OUT/'handoff'
REPORT=REPO/'analysis/nes-fps1437.json'
GUIDE='\n'.join([PREVIOUS.splitlines()[0],
    '1436에서 firmware.stm만 변경되었습니다. 판본을 섞지 말고 전체 묶음을 설치하세요.',
    *PREVIOUS.splitlines()[2:]])
GUIDE=GUIDE.replace('위로 약 3초 후 오른쪽으로','위로 약 3초 후 멈추지 말고 오른쪽으로')


def evidence():
    def read(name):
        return json.loads((OUT/(name+'.json')).read_bytes())
    # Use the previous 1436 physical run, never the current build for the baseline.
    old=read('../nes-window1436/hardware1436-01')['editions']['1436']
    assert old['summary']['shows']==488 and old['summary']['over60ms']==0
    checks=sender(ARM,OUT,1437)
    interrupted=read('abort-pan')
    assert interrupted['firmware']==checks['firmware']
    assert all(interrupted['rows'][m]==dict(left=32,turn=12) for m in MODES)
    checks['interrupted_after_request']=interrupted['rows']
    small=read('small')
    assert set(small)=={f'{i:02x}' for i in IDS}
    assert all(r==small['84'] and r[0]['strips']==[2,3] for r in small.values())
    cases=read('schedules-final')
    cpu=read('cpu03/result')
    assert cpu['program']==sha(bytes.fromhex(PROGRAM.read_text()))
    summary={}
    for scene in ('left','turn'):
        runs={}
        for variant in ('base',ARM.name):
            track=cases[variant][scene]
            assert track['pixels']==cases['base'][scene]['pixels']
            data=(OUT/f'{scene}-{variant}.txt').read_bytes()
            assert sha(data)==track['trace']
            ids=[r['g'] for r in track['samples']]
            assert ids==[r['g'] for r in cases['base'][scene]['samples']]
            sample=[]
            for delay in (0,120000,240000):
                key=f'{scene}-{variant}-{delay}'
                assert (OUT/'cpu03'/key/'feed.txt').read_bytes()==data
                sample.extend(r for r in cpu['trials'][key] if r['g'] in ids)
            assert len(sample)==18
            runs[variant]=dict(samples=len(sample),late_vram_B=mean(r['late_vram'] for r in sample),
                head_ack_ms=round(mean(r['head_ack'] for r in sample)*1000/MASTER,4),
                seal_ack_ms=round(mean(r['seal_ack'] for r in sample)*1000/MASTER,4))
        summary[scene]=runs
    assert summary['left']['pan']['late_vram_B']<summary['left']['base']['late_vram_B']
    return dict(edition=1437,base=1436,measured_1436=old['summary'],hardware_1437=None,
                sender=checks,small=small,model=cpu['scope'],receiver=cpu['program'],
                timing=summary,schedules=cases)


def verify():
    report=json.loads(REPORT.read_bytes())
    for mode in MODES:
        data=report['files'][mode]
        name=f'NES-1437-{mode.upper()}-SD-ROOT.zip'
        assert data['name']==name and sha((HANDOFF/name).read_bytes())==data['sha256']
        with ZipFile(PRIOR/'handoff'/name.replace('1437','1436')) as before, ZipFile(HANDOFF/name) as z:
            assert not z.testzip() and len(set(z.namelist()))==len(z.namelist())
            assert set(z.namelist())==set(before.namelist())
            files={p[8:]:sha(z.read(p)) for p in z.namelist() if p.startswith('sd2snes/')}
            assert sum(k.startswith('nes-') for k in files)==37
            assert {k for k,v in files.items() if v!=sha(before.read('sd2snes/'+k))}=={'firmware.stm'}
            manifest=json.loads(z.read('manifest.json'))
            assert manifest['edition']==1437 and manifest['profile']==mode and manifest['files']==files
            assert before.read('sd2snes/firmware.stm')==(BASE/mode/FIRMWARE).read_bytes()
            fw=z.read('sd2snes/firmware.stm')
            assert fw==(ARM/mode/FIRMWARE).read_bytes() and len(fw)<=212992 and fw[:4]==b'STM3'
            assert sha(fw)==report['sender']['firmware'][mode]
            size,crc,inv=unpack_from('<III',fw,8)
            assert size+512==len(fw) and crc32(fw[512:])==crc==inv^0xffffffff
            assert (b'debug1437' in fw)==(mode=='debug') and b'debug1436' not in fw
            print('PASS',name,len(fw),data['sha256'])


def package():
    result=evidence()
    HANDOFF.mkdir(exist_ok=True)
    result['files']={}
    for mode in MODES:
        n,h=archive(mode,{},edition=1437,previous=PRIOR,root=ARM,dest=HANDOFF,instructions=GUIDE)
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
