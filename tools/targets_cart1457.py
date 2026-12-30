# SPDX-License-Identifier: MIT
"""Resolve local test subjects with both linked 1457 FAT menu selectors."""
import json
from nes_library1458 import index
from zipfile import ZipFile
from zlib import crc32

from check_surom1085 import Machine, drive, classify, fat16
from prepare_cart1457 import OUT, ARM, MODES, PRIOR


def route(src, raw):
    m = Machine(src, drive(raw))
    m.u.mem_map(0xe000e000, 4096)
    ptr = m.sym['file_lfn']
    m.u.mem_write(ptr, b'0:/test.nes\0')
    fn, = [k for k in m.sym if k.startswith('nes_menu_select_rom')]
    assert m.call(fn, ptr) == 1
    name = bytes(m.u.mem_read(m.sym['nes_board_file'], 32)).split(b'\0')[0].decode()
    assert name.startswith('/sd2snes/nes-') and name.endswith('.bi3')
    return m.u.mem_read(m.sym['nes_board_id'], 1)[0], name[13:-4]


def scan(arm):
    roots = [arm / mode / 'link/src' for mode in MODES]
    reported = []
    for mode in MODES:
        with ZipFile(PRIOR / 'handoff' / f'NES-1456-{mode.upper()}-SD-ROOT.zip') as z:
            files = json.loads(z.read('manifest.json'))['files']
            reported.append({n[4:-4] for n in files if n.startswith('nes-') and n.endswith('.bi3')})
    assert len(reported[0]) == 41 and reported[0] == reported[1]
    boards = {name: [] for name in sorted(reported[0])}
    classifiers = [Machine(src, fat16()) for src in roots]
    skipped = 0
    for _, paths in index().values():
        for path in paths:
            folder = path.parent.name
            raw = path.read_bytes()
            chips = {classify(m, raw[:16], len(raw)) for m in classifiers} if len(raw) >= 16 else {0}
            assert len(chips) == 1, path.name
            chip = chips.pop()
            if not chip:
                skipped += 1
                continue
            results = {route(src, raw) for src in roots}
            assert len(results) == 1, path.name
            chosen, image = results.pop()
            assert chosen == chip, path.name
            row = dict(folder=folder, file=path.name, crc32=f'{crc32(raw):08x}', id=f'{chip:02x}')
            boards[image].append(row)
            print(image, row, flush=True)
    return dict(modes=list(MODES), unsupported=skipped, accepted=sum(map(len, boards.values())), boards=boards)


def main():
    out = scan(ARM)
    data = json.dumps(out, ensure_ascii=False, indent=2) + '\n'
    (OUT / 'library-targets.json').write_text(data, encoding='utf-8')
    # Never replace the fixture labels for an existing generation.
    if not (OUT / 'targets.json').exists():
        (OUT / 'targets.json').write_text(data, encoding='utf-8')


if __name__ == '__main__':
    main()
