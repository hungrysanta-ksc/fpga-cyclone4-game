# SPDX-License-Identifier: MIT
"""Verify both fitted boards and apply just the three changed files to 1425."""
import json
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile, ZIP_DEFLATED

from arm_cart1426 import ARM
from board_cart1426 import OUT, PRIOR, TRIALS
from check_cart1426 import AFFECTED, FIRMWARE
from package_boards1311 import sha
from package_cart1425 import load, REPO
from saiscene_cart1426 import motion
from star_cart1424 import measure
from verify_cart1426 import pressure
import package_cart1425 as prior

HANDOFF = OUT/'handoff'
MODES = ('debug', 'release')


def archive(mode, updates):
    name = f'NES-1426-{mode.upper()}-SD-ROOT.zip'
    with ZipFile(PRIOR/'handoff'/name.replace('1426', '1425')) as src:
        data = {k[8:]: src.read(k) for k in src.namelist() if k.startswith('sd2snes/')}
        prior = json.loads(src.read('manifest.json'))['files']
        assert prior == {n: sha(d) for n, d in data.items()}
    data.update(updates)
    fw = (ARM/mode/FIRMWARE).read_bytes()
    assert len(fw) <= 212992
    if mode == 'debug':
        assert b'debug1426' in fw and b'DEBUG1426' in fw
    data['firmware.stm'] = fw
    hashes = {n: sha(d) for n, d in data.items()}
    assert prior.keys() == hashes.keys() and sum(n.startswith('nes-') for n in hashes) == 37
    assert {n for n in hashes if hashes[n] != prior[n]} == set(updates) | {'firmware.stm'}
    if mode == 'release':
        with ZipFile(HANDOFF/name.replace('RELEASE','DEBUG')) as z:
            debug = json.loads(z.read('manifest.json'))['files']
        assert {n for n in hashes if hashes[n] != debug[n]} == {'firmware.stm','nes-chrram.bi3'}
    note = ('디버그판은 60초에 자동 종료됩니다. 종료 후 debug1426 로그 네 개를 확인하세요.'
            if mode == 'debug' else '배포판에는 60초 제한과 진단 로그 기록이 없습니다.')
    guide = f"""NES 1426 {mode}
{note}
세이브를 백업하고 한 판본의 sd2snes 폴더를 SD 루트에 덮어쓰세요.
서유기 월드 2는 전원을 켠 후 나뭇잎이 보일 때까지 기다리고 타이틀에서 START를 누르세요.
손오공이 위로 날아가는 장면과 첫 스테이지 피격 직후의 깜빡임을 확인하세요.
아스트로 닌자맨은 기존 슬롯 1을 불러온 뒤 A를 누른 채 진행해 보세요. DX도 스테이지에서 이동과 사격을 확인하세요.
L+R로 메뉴를 열어 빈 슬롯에 SAVE STATE를 실행하세요. 이동 후 LOAD STATE로 복귀하세요.
EXIT TO MENU로 나간 후 같은 게임을 다시 선택하고 저장한 슬롯을 불러오세요.
"""
    with ZipFile(HANDOFF/name, 'w', ZIP_DEFLATED, compresslevel=9) as z:
        for n, blob in data.items():
            z.writestr('sd2snes/'+n, blob)
        z.writestr('manifest.json', json.dumps(dict(edition=1426, profile=mode, files=hashes), indent=2))
        z.writestr('README-KO.txt', guide.replace('\n','\r\n').encode('utf-8-sig'))
    with ZipFile(HANDOFF/name) as z:
        assert z.testzip() is None and len(z.namelist()) == len(data)+2
        for n, blob in data.items():
            assert z.read('sd2snes/'+n) == blob
    return name, sha((HANDOFF/name).read_bytes())


def star_baseline():
    # Hardware captures from 1423 only. Count ACKs in [16,54).
    runs = []
    for i in range(4):
        row = measure(Path.home()/'Downloads', 1423, i)
        runs.append(dict(index=i, sha256=row['sha256'], active=row['windows']['16-54']))
    assert len({r['sha256']['frame'] for r in runs}) == len(runs)
    total = sum(r['active']['acks'] for r in runs)
    return dict(edition=1423, window_s=[16,54], runs=runs, fps=round(total/(4*38),5))


def package():
    arm = load(ARM/'verified.json')
    assert set(arm) == set(AFFECTED)
    assert all(v['debug_and_release'] and v['return_to_menu'] for v in arm.values())
    tests = load(OUT/'replay.json')
    tests['sai']['pc_motion'] = motion(ARM)
    for key in ('resumeb130', 'astro1298'):
        tests[key] = pressure(key)
    stress = load(OUT/'slots/stress.json')
    assert len(stress['keys'])==14
    for d in ('0','8','31'):
        assert all(stress['delays'][d][mode]['retired']==14 for mode in MODES)
    assert all(tests[k+'_sink']['debug']==tests[k+'_sink']['release']
               for k in ('sai','sai_loop','spartan','astro','dx'))
    with patch.object(prior, 'TRIALS', {k:OUT/v[1] for k,v in TRIALS.items()}):
        updates, checks = prior.verify_boards()
    assert set(updates)=={'nes-m36.bi3','nes-jh.bi3'}
    info = dict(edition=1426, baseline=1425, arm=arm, boards=checks, tests=tests, stress=stress,
                reference_estimates=load(OUT/'survey/reference.json'), star_baseline=star_baseline())
    HANDOFF.mkdir(exist_ok=True)
    hashes = dict(archive(mode, updates) for mode in MODES)
    info['archives'] = hashes
    (HANDOFF/'SHA256.txt').write_text(''.join(f'{h}  {n}\n' for n,h in hashes.items()))
    (REPO/'analysis/nes-cart1426.json').write_bytes((json.dumps(info, indent=2)+'\n').encode())
    print(hashes)


if __name__=='__main__':
    package()
