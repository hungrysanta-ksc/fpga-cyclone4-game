# SPDX-License-Identifier: MIT
"""Join the shipped image inventory, linked FAT routes and local quick-slot headers."""
import json
from pathlib import Path
from struct import unpack_from
from zlib import crc32
from prepare_cart1457 import OUT


def slots(d, key, size):
    rows = set()
    for p in d.glob(f'{key}-*.nsv'):
        b = p.read_bytes()
        if len(b) < 36 or b[:4] != b'NESS':
            continue
        version, rom, cart, slot, n, gen, body, header = unpack_from('<8I', b, 4)
        if (version, rom, cart, n, body, header) != (1, int(key, 16), size, len(b)-36,
                                                  crc32(b[36:]), crc32(b[:32])):
            continue
        if slot and n >= 16 and n % 8 == 0 and unpack_from('<I', b, 40)[0] == n//4:
            rows.add(slot)
    return sorted(rows)


def write_list():
    d = Path.home()/'Downloads'
    audit = json.loads((OUT/'audit.json').read_bytes())
    targets = json.loads((OUT/'targets.json').read_bytes())
    assert set(targets['boards']) == set(audit['boards'])
    grouped = {}
    for board in audit['unguarded']:
        group = {}
        for row in targets['boards'][board]:
            key = row['crc32']
            raw = (d/row['folder']/row['file']).read_bytes()
            assert crc32(raw) == int(key, 16)
            entry = group.setdefault(key, dict(id=row['id'], files=[], slots=slots(d, key, len(raw)-16)))
            assert entry['id'] == row['id']
            entry['files'].append(row['folder']+'/'+row['file'])
        assert group
        grouped[board] = group
    listed = [k for k, group in grouped.items() if any(r['slots'] for r in group.values())]
    total = sum(map(len, grouped.values()))
    lines = [
        'NES 1457 퀵로드 테스트 목록',
        '',
        f'1456에서 복원 중 새 ROM 읽기를 막는 처리가 빠진 {len(grouped)}개 보드에 연결되는 ROM {total}종입니다.',
        '1457은 MXR을 수정했습니다. 다른 보드는 가능성을 점검하는 용도이며 같은 오류가 확인된 것은 아닙니다.',
        '경로는 Downloads 기준입니다. 파일명 뒤의 숫자는 헤더·본문 CRC가 맞는 기존 퀵세이브 슬롯입니다.',
        '슬롯이 없으면 실제 플레이에 들어간 뒤 빈 슬롯에 저장하세요. 기존 슬롯은 덮어쓰지 마세요.',
        'L+R에서 퀵로드 후 이동, 같은 슬롯 재로드, SD 메뉴 복귀와 재실행 후 로드를 확인하세요.',
        '실패하면 1457 디버그의 game-last, stop, progress, frame 로그 네 개를 같은 회차로 모아 주세요.',
        '디버그는 60초 제한이 있습니다. 배포판에는 제한이 없습니다.',
    ]
    for title, boards in [('수정 확인', ['mxr']), ('기존 슬롯 우선', sorted(set(listed)-{'mxr'})),
                          ('게임 진행 후 빈 슬롯에 저장', sorted(set(grouped)-set(listed)))]:
        lines += ['', '==== '+title+' ====']
        for board in boards:
            lines += ['', 'nes-'+board+'.bi3']
            for key, entry in sorted(grouped[board].items(), key=lambda pair: not pair[1]['slots']):
                label = ('  [슬롯 '+', '.join(map(str, entry['slots']))+']') if entry['slots'] else ''
                if key == 'c619bed9':
                    label += '  [캐슬 퀘스트는 실행 확인 보류로 테스트에서 제외]'
                for path in entry['files']:
                    lines.append(f"  {key}  {path}{label}")
    result = dict(boards=len(grouped), unique_roms=total, boards_with_slots=listed, roms=grouped)
    (OUT/'test-list.json').write_text(json.dumps(result, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    dest = OUT/'handoff'
    dest.mkdir(exist_ok=True)
    (dest/'NES-1457-TEST-ROMS.txt').write_bytes(('\r\n'.join(lines)+'\r\n').encode('utf-8-sig'))
    print(len(grouped), total, listed)
    return result


if __name__ == '__main__':
    write_list()
