# SPDX-License-Identifier: MIT
"""Bind the MXR fix to the fitted inputs, two actual archives and the reload checks."""
import json
from struct import unpack_from
from zipfile import ZipFile
from zlib import crc32

from audit_cart1457 import check_image
from package_boards1311 import sha
from package_fps1427 import archive
from prepare_cart1457 import ARM, MODES, OUT, PRIOR, REPO
from list_cart1457 import write_list

GUIDE = """기존 세이브를 보관하고 한 판본의 sd2snes 폴더를 SD 루트에 덮어쓰세요.
같은 종류의 1456에서 올릴 때 배포판은 nes-mxr.bi3만 바뀝니다.
디버그판은 nes-mxr.bi3와 firmware.stm 두 파일이 바뀝니다.
여신전생 1 K_v54의 기존 슬롯 1을 불러오세요. 이동 후 같은 슬롯을 다시 불러오세요.
L+R로 메뉴를 열어 빈 슬롯에 저장하고, SD 메뉴에서 재실행한 뒤 새 슬롯도 확인하세요.
라그랑주 포인트를 포함한 나머지 40개의 보드 이미지는 1456과 같습니다."""


def read(name):
    return json.loads((OUT/name).read_bytes())


def package():
    fit = read('verified.json')
    image = (OUT/'nes-mxr.bi3').read_bytes()
    assert fit['STA_checks'] == 57 and fit['min_slack_ns'] >= 0 and sha(image) == fit['image_sha256']
    guarded, record = check_image(OUT.parent, 'mxr', 'nes-window1457/fit', image)
    assert guarded and record['rbf_sha256'] == fit['rbf_sha256']
    audit = read('audit.json')
    assert audit['image_count'] == 41 and len(audit['unguarded']) == 21 and 'mxr' in audit['unguarded']
    comparison = read('port/comparison.json')
    assert comparison['old']['refused_index'] == 2 and comparison['old']['status'] == '99'
    assert comparison['fixed']['words_accepted'] == 2146 and comparison['fixed']['transient_reads'] == 0
    assert comparison['fixed']['defined_pixels'] == 57344
    assert any('PASS STOP' in row for row in read('port/summary.json'))
    tests = {key: read(key+'.json') for key in ('reload', 'controls', 'routes')}
    assert tests['reload']['cases']['normal']['words'] == 2146
    assert tests['reload']['debug_qs'] == '00020099'
    assert all(tests['routes'][mode]['changed'] == 0 for mode in MODES)
    assert set(tests['controls']) == {'d494ce84', '086ae413', '23602799'}
    tests['retained'] = read('candidate/retained.json')
    tests['wire_replay_from_1456'] = read('replay.json')['wire']
    assert tests['wire_replay_from_1456']['pixels'] == 172032
    assert len(tests['retained']) == 14
    inventory = write_list()
    files = {}
    dest = OUT/'handoff'
    for mode in MODES:
        name, digest = archive(mode, {'nes-mxr.bi3':image}, edition=1457, previous=PRIOR,
                               root=ARM, dest=dest, instructions=GUIDE, prior_images=41,
                               reuse_release_firmware=True)
        with ZipFile(dest/name) as z, ZipFile(PRIOR/'handoff'/name.replace('1457', '1456')) as old:
            assert z.testzip() is None and set(z.namelist()) == set(old.namelist())
            names = [n for n in z.namelist() if n.startswith('sd2snes/')]
            changed = {n[8:] for n in names if z.read(n) != old.read(n)}
            assert changed == ({'nes-mxr.bi3','firmware.stm'} if mode == 'debug' else {'nes-mxr.bi3'})
            assert json.loads(z.read('manifest.json'))['files'] == {n[8:]:sha(z.read(n)) for n in names}
            assert not any(n.lower().endswith(('.nes','.nsv','.srm','.mp4')) for n in z.namelist())
            fw = z.read('sd2snes/firmware.stm')
            size, crc, inv = unpack_from('<III', fw, 8)
            assert fw[:4] == b'STM3' and size+512 == len(fw) and crc32(fw[512:]) == crc == inv ^ 0xffffffff
            assert (b'debug1457' in fw) == (mode == 'debug')
            for board, evidence in audit['boards'].items():
                expected = record if board == 'mxr' else evidence.get(mode, evidence['release'])
                assert sha(z.read(f'sd2snes/nes-{board}.bi3')) == expected['bi3_sha256']
        files[name] = dict(sha256=digest, firmware_bytes=len(fw), firmware_sha256=sha(fw), changed=sorted(changed))
    (dest/'SHA256.txt').write_bytes(''.join(v['sha256']+'  '+n+'\n' for n,v in files.items()).encode())
    missing = sorted(set(audit['unguarded'])-{'mxr'})
    tests['selectors'] = {key:read('targets.json')[key] for key in ['accepted','unsupported']}
    report = dict(edition=1457, prior=1456, images=41, files=files, physical_verified=False,
                  fit=fit, spi=comparison, arm=tests, guarded=sorted(audit['guarded']+['mxr']),
                  guard_missing=missing, boards_with_verified_slot_headers=inventory['boards_with_slots'],
                  baseline_roms=inventory['unique_roms'], baseline_audit_sha256=sha((OUT/'audit.json').read_bytes()))
    (REPO/'analysis/nes-cart1457.json').write_bytes((json.dumps(report, indent=2)+'\n').encode())
    print(files, flush=True)


if __name__ == '__main__':
    package()
