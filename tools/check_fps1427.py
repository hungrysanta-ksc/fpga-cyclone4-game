# SPDX-License-Identifier: MIT
"""Exercise the linked fast or scroll firmware in a simulated FAT and SPI host."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from unittest.mock import patch
from zipfile import ZipFile
from zlib import crc32

import check_cart1426 as prior
from check_fps1414 import SIZES, OLD_FAST, probe
from prepare_fps1414 import AXD_IDS
from prepare_fps1427 import OUT, BASE, IDS, TREE, IMAGE
from scene_fps1427 import ROM, CRC

MODES = ('debug', 'release')
GAMES = dict(prior.GAMES, star=(0x81, TREE, 2658))
BEGIN = dict(prior.BEGIN, star=106)
# Neighbor 0x82 and 0x95 are already fast. The others below must stay slow.
UNCHANGED = (0x80, 0x83, 0x93, 0x96, 0x9a, 0x9c, 0xac, 0xb1)
ALREADY_FAST = (*AXD_IDS, 0xc4, *OLD_FAST)


def rom(key):
    return ROM if key == 'star' else prior.rom(key)


def firmware(root, mode):
    name = f'NES-1426-{mode.upper()}-SD-ROOT.zip'
    with ZipFile(OUT.parent/'nes-window1426/handoff'/name) as z:
        old = z.read('sd2snes/firmware.stm')
    assert old == (BASE/mode/prior.FIRMWARE).read_bytes()
    fw = (root/mode/prior.FIRMWARE).read_bytes()
    assert old != fw and len(fw) <= 212992
    if mode == 'debug':
        assert b'debug1427' in fw and b'DEBUG1427' in fw
        assert b'debug1426' not in fw and b'DEBUG1426' not in fw
    return len(fw)


def speeds(root, mode):
    # The DMA setup, clock select, CS and SPI restore run in the linked ELF.
    assert set(IDS) == {0x81, 0x94, 0x9b, 0xae, 0xaf}
    assert not set(UNCHANGED) & set(IDS + ALREADY_FAST)
    result = {}
    for version, arm, boards in ((1426, BASE, IDS),
                                 (1427, root, IDS + UNCHANGED + ALREADY_FAST)):
        frequencies = result[str(version)] = {}
        for board in boards:
            row = frequencies[f'{board:02x}'] = {}
            for op, size in SIZES.items():
                hz = probe(arm/mode/'link/src/obj-nes-100/sd2snes.elf', op, size, board)[-1]
                fast = board in ALREADY_FAST or (version == 1427 and board in IDS)
                expected = 5250000 if fast and op not in (0xeb, 0x70, 0x73) else 2625000
                assert hz == expected, (version, mode, board, op, hz, expected)
                row[f'{op:02x}'] = hz
    print('PASS SPI', mode, flush=True)
    return result


def route(root, key):
    raw = rom(key).read_bytes()
    chip, image, words = GAMES[key]
    if key == 'star':
        assert crc32(raw) == CRC and 'nes-'+image+'.bi3' == IMAGE
    with patch.multiple(prior.linked, GAMES=GAMES, rom=rom):
        prior.linked.check(root, key, trace=True)
    info = json.loads((root/f'{key}-check.json').read_bytes())
    assert info['retail']['menu_released'] and not info['retail']['sd_writes']
    sample = None
    if key != 'star':
        sample = (prior.PREV/(prior.SCENES[key]+'-gameplay.bin')).read_bytes()
        assert len(sample) == words*8
    battery = bool(raw[6] & 2)
    for fast, mode in enumerate(MODES):
        trace = (root/f'{key}-{mode}.spi').read_bytes()
        assert next(trace[i+4] for i in range(0, len(trace), 8) if trace[i]==0x60) == BEGIN[key]+fast
        if sample is not None:
            restored = prior.state(chip, crc32(raw), len(raw)-16, len(sample), root=root,
                                   mode=mode, battery_bytes=8192, has_battery=battery,
                                   header_battery=battery, check_lengths=True, gameplay=sample)
            assert restored == sample
    print('PASS route', key, flush=True)
    return dict(image=image, profile=chip, begin=BEGIN[key], battery=battery,
                old_slot=len(sample) if sample else None, debug_and_release=True,
                return_to_menu=True)


def check(trial):
    root = OUT/trial
    sizes = {m: firmware(root, m) for m in MODES}
    with ProcessPoolExecutor(max_workers=3) as pool:
        spi = {m: pool.submit(speeds, root, m) for m in MODES}
        routes = {k: pool.submit(route, root, k) for k in ('star', *prior.AFFECTED)}
        summary = dict(firmware=sizes, routes={k:f.result() for k,f in routes.items()},
                       spi={m:f.result() for m,f in spi.items()})
    assert summary['spi']['debug'] == summary['spi']['release']
    (root/'verified.json').write_text(json.dumps(summary, indent=2)+'\n')
    print('PASS 1427', trial, sizes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('trial', choices=('scroll', 'fast'), nargs='?', default='scroll')
    check(parser.parse_args().trial)
