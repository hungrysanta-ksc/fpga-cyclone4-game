# SPDX-License-Identifier: MIT
"""Check 1432/1433 linked ARM menu routes with real cartridges on virtual FAT16.

Run from the repository root. --rom-root may point to a flat directory of
local .nes files or one containing test, nes2..nes9, frame and fixed* folders.
Only checksums and logical names enter the report.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from zlib import crc32

from check_boards1312 import select
from prepare_fps1432 import ARM as BASE, MODES, OUT as PRIOR

OUT = PRIOR.parent / 'nes-window1433'
ARM = OUT / 'shared'

# Full-file CRCs distinguish the two FFIII headers and the two Tenchi II
# mapper layouts. Board selection itself runs in each linked ARM binary.
GAMES = {
    'tenchi1_ko_112': (0xa650a46c, 0x86, 'sxu'),
    'tenchi2_ko': (0xf0bb7202, 0x84, 'm5u'),
    'tenchi2_ko_091': (0xe0b5fb0c, 0xbf, 'cool'),
    'ff1_ko': (0xd7712479, 0x8f, 'ms'),
    'ff2_ko': (0xcfb3ce5b, 0x80, 'sxu'),
    'ff1_and_2_jp': (0x6f8906ad, 0x86, 'sxu'),
    'ff3_jp_ines': (0x170163f1, 0x7d, 'chrram'),
    'ff3_jp_nes2': (0x4ea1e076, 0x7d, 'chrram'),
    'ff3_ko_121': (0x4be84aa7, 0x7d, 'chrram'),
    'ff3_ko_124': (0x3b0f3aa5, 0xc1, 'm5f'),
    'castlevania2_us': (0xa9c2c503, 0x94, 'cs1'),
    'castlevania3_us': (0x7cc9c669, 0x9c, 'x5u'),
    'akumajou_densetsu_jp': (0x871fd397, 0x8d, 'vrc6'),
    'zelda1_ko': (0xdf472057, 0x85, 'ms'),
    'zelda2_ko': (0x5696ba15, 0x85, 'ms'),
}
# Other local titles sharing a newly enabled profile.
SHARED = {
    'asteka2_ko': (0xceabd621, 0x85, 'ms'),
    'dq4_jp': (0xa1489f3e, 0x86, 'sxu'),
    'cocoron_ko': (0xc913299c, 0x86, 'sxu'),
    'herakles2_ko': (0x69ecbeaa, 0x86, 'sxu'),
    'jesus_ko': (0x7b93a2a4, 0x8f, 'ms'),
    'hokuto3_ko': (0xe7a86b78, 0x8f, 'ms'),
}
CASES = GAMES | SHARED


def read_roms(root):
    wanted = {crc: key for key, (crc, _, _) in CASES.items()}
    assert len(wanted) == len(CASES)
    files = list(root.glob('*.nes'))
    for pattern in ('test', 'nes[2-9]', 'frame', 'fixed*'):
        for folder in root.glob(pattern):
            if folder.is_dir():
                files.extend(folder.rglob('*.nes'))
    found = {}
    for path in files:
        raw = path.read_bytes()
        key = wanted.get(crc32(raw))
        if key is not None:
            assert found.setdefault(key, raw) == raw, key
    if missing := sorted(CASES.keys() - found.keys()):
        raise FileNotFoundError('Missing local .nes CRCs: ' + ', '.join(
            f'{key}={CASES[key][0]:08x}' for key in missing))
    first, second = found['ff3_jp_ines'], found['ff3_jp_nes2']
    assert first[7] & 12 == 0 and second[7] & 12 == 8
    assert first[16:] == second[16:]
    assert len({found[key][16:] for key in GAMES}) == 14
    return found


def check(root, mode, roms):
    for key, (_, board, image) in CASES.items():
        try:
            # select executes nes_menu_select_rom and nes_image_id. It also
            # checks mirroring, battery flags and rejects both size +/- 1.
            select(root, mode, roms[key], board, f'/sd2snes/nes-{image}.bi3')
        except AssertionError as error:
            raise AssertionError((root.parent.name, mode, key)) from error
    firmware = root / mode / 'link/src/obj-nes-100/firmware.stm'
    print('PASS', root.parent.name, mode, len(CASES), 'menu selections', flush=True)
    return dict(firmware_sha256=sha256(firmware.read_bytes()).hexdigest(),
                menu_selections=len(CASES), invalid_sizes_rejected=2 * len(CASES))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rom-root', type=Path, default=Path.home() / 'Downloads')
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument('--baseline-only', action='store_true')
    choice.add_argument('--arm', choices=('motion', 'whole', 'shared'), default=ARM.name)
    args = parser.parse_args()
    if not __debug__:
        parser.error('Run without -O to enable the linked selector assertions.')
    roms = read_roms(args.rom_root)
    versions = {'1432': BASE}
    if not args.baseline_only:
        versions['1433'] = OUT / args.arm
    checks = {v: {m: check(root, m, roms) for m in MODES} for v, root in versions.items()}
    rows = {}
    for key, (crc, board, image) in CASES.items():
        raw = roms[key]
        rows[key] = dict(crc32=f'{crc:08x}', body_crc32=f'{crc32(raw[16:]):08x}',
                         board=f'{board:02x}', image=f'nes-{image}.bi3',
                         bytes=len(raw), shared_control=key in SHARED)
    report = dict(series_files=len(GAMES), series_payloads=14, shared_controls=len(SHARED),
                  matching_routes=rows, checks=checks)
    OUT.mkdir(exist_ok=True)
    suffix = '-1432' if args.baseline_only else '' if args.arm == 'motion' else '-' + args.arm
    output = OUT / f'routes{suffix}.json'
    data = (json.dumps(report, indent=2) + '\n').encode()
    if output.exists() and output.read_bytes() != data:
        raise FileExistsError(f'Preserve the previous {output.name} before a new run')
    if not output.exists():
        output.write_bytes(data)


if __name__ == '__main__':
    main()
