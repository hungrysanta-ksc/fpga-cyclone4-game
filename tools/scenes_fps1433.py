# SPDX-License-Identifier: MIT
"""Replay retained PPU captures separately from directed tile pans on their maps."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from zlib import crc32

from check_tenchi1071 import inspect_plans
from plan_cart1106 import execute, fields
from play_boards1359 import rom
from prepare_boards1311 import PROBES
from prepare_fps1433 import ARM, BASE, MODES, OUT
from replay_fps1432 import picture
from ring_fps1430 import Trial, layout, state, video, words, R
from test_boards1336 import seed as sx
from test_cart1102 import seed as ms

# The 1360 "b" slot has an aligned split between the two horizontal pages.
# "castle" on the same board has two raw scanlines and must stay on fallback.
SCENES = {
    'zelda1_ko': (1334, 2, 'zelda2550', 0x85),
    'ff1_and_2_jp': (1336, 3, 'ffmix5100', 0x86),
    'ff2_ko': (1336, 3, 'fftwo4200', 0x80),
    'castlevania3_us_slot_b': (1360, 2, 'b', 0x9c),
    'tenchi2_ko_091_early': (1413, 1, 'ten2400', 0xbf),
    'jesus_ko_control': (1334, 2, 'jesus5400', 0x8f),
    'asteka2_ko_control': (1413, 2, 'ast4552', 0x85),
    'zelda2_ko': (1334, 2, 'link2700', 0x85),
    'ff3_ko_124': (1413, 2, 'dqk', 0xc1),
    'tenchi1_ko': (1336, 3, 'tenchi22', 0x86),
    'castlevania3_us_stairs': (1360, 2, 'castle', 0x9c),
}
FALLBACK = {'link2700': 1, 'tenchi22': 4, 'castle': 2, 'dqk': 1}
STEPS = {
    'vertical': (0, 0, -1, -1, -1, -2, -2, -2, -1, -1, 0, 0, 0),
    'horizontal': (0, 0, -1, -1, -2, -2, -3, -3, -3, -2, -2, -1, -1,
                   0, 0, 1, 1, 2, 2, 2, 1, 1, 0, 0, 0),
}
PIXELS = 256 * 224


def source(edition, trial):
    sub = f'sim{trial}' if edition == 1413 else f'trial{trial:02d}'
    return PROBES / f'nes-window{edition}/{sub}'


def capture(edition, trial, key, board):
    folder = source(edition, trial)
    if edition == 1413:
        logs = OUT/('scenes-pins03' if board == 0xbf else 'scenes-pins01')
        record = json.loads((logs/'index.json').read_bytes())[key]
        assert record['pins_sha256'] == sha256((folder/f'{key}-pins.txt').read_bytes()).hexdigest()
        assert 'valid=1 errors=0000000 patcherr=00' in record['status']
        parts = fields(key, OUT=logs, edition=1433)
        assert sum(map(len, parts)) == record['words']
    else:
        parts = fields(key, OUT=folder, edition=edition)
    pixels = bytearray()
    for line in (folder / f'{key}-pins.txt').read_bytes().splitlines():
        _, _, y, x, c = line.split()
        y, x = int(y, 16) - 8, int(x, 16) - 2
        if 0 <= y < 224 and 0 <= x < 256:
            assert len(pixels) == 256*y+x
            pixels.append(int(c, 16))
    assert len(pixels) == PIXELS and len(parts[5]) == 32
    assert not parts[3] and len(parts[7]) == FALLBACK.get(key, 0)*256
    if edition == 1334:
        pattern = ms(key, OUT=folder.parent/'captures')[784:8976]
    elif edition == 1336:
        pattern = sx(key)[784:784+(16384 if board == 0x80 else 8192)]
    elif edition == 1413:
        # dqk is the reused MMC5 testbench key for FF3 1.24 at NMI 3010.
        # Its slot stores 1024 bytes of mapper ExRAM before the pattern RAM.
        off = 1800 if board == 0xc1 else 784
        size = 65536 if board == 0xbf else 8192
        pattern = (folder/f'{key}-gameplay.bin').read_bytes()[off:off+size]
        assert len(pattern) == size
    else:
        data = rom('castle').read_bytes()
        assert crc32(data) == 0x7cc9c669
        pattern = data[16+262144:]
    return parts, bytes(pattern), bytes(pixels)


def pan(parts, axis, delta):
    """Keep sprites, CHR and palette fixed. Rotate only the BG and matching hints."""
    assert parts[1] == list(range(224)) and len(parts[0]) == 28*33
    assert not any((w >> 30) & 7 for w in parts[4])
    if not delta:
        return parts
    x, y = (delta, 0) if axis == 'horizontal' else (0, delta)
    shifted = parts[:]
    shifted[0] = [parts[0][((j+y) % 28)*33 + ((i+x) % 32 if x else i)]
                  for j in range(28) for i in range(33)]
    shifted[4] = []
    for w in parts[4]:
        col = (w & 31) + ((w >> 5) & 32) + x
        row = (((w >> 5) & 31) + y) % 30
        shifted[4].append((w & ~0x7ff) | (col & 31) | ((col & 32) << 5) | (row << 5))
    return shifted


def upload(tx, bank, oam, cgram, pattern):
    # The 1360 board has 8192 physical patterns, above 1427's 2048-tag limit.
    for slot, (desc, tags) in video.decode(tx).items():
        if desc == b'\x82':
            bank[0][slot] = bytes(16)
            continue
        assert desc[0] == 128+slot[0]
        tag = int.from_bytes(desc[3:5], 'little')
        mask = desc[5] if slot[0] else 255
        assert tags == (tag,)*(2*mask.bit_count()) and tag < len(pattern)//16
        bank[0][slot] = bytes(pattern[16*tag+i] if mask >> (i % 8) & 1 else 0
                              for i in range(16))
    return video.upload([q for q in tx if q[0] != 233], bank, oam, cgram, pattern)


def raw_control(root, mode, key, board, parts, pattern, pixels, page):
    """Use the linked cold planner for patched backgrounds, inserting captured raw lines."""
    cart = 'ex5s' if board == 0x9c else 'ordinary'
    render = inspect_plans({key: pixels}, pattern, explicit_alt=True)

    def check(k, m, writer, out, v):
        finish = render(k, m, writer, out, v)

        def inspect(scroll, geometry):
            assert m.u.mem_read(out + v['map'], 4096) == page
            return finish(scroll, geometry)
        return inspect

    result = execute(root, mode, key, parts, CARTS={cart: (board,)}, GAMES={key: (cart, 0)},
                     inspect_frame=check)
    assert result['valid'] and result['reconstructed_pixels'] == PIXELS
    assert not result['reconstructed_mismatches'], (key, result)


def replay(m, root, mode, key, board, capture_data, axis):
    parts, pattern, pins = capture_data
    frames = [parts] if axis == 'capture' else [pan(parts, axis, d) for d in STEPS[axis]]
    m.restart([video.blocks(p, generation=i, wide=board == 0x9c)
               for i, p in enumerate(frames, 1)])
    m.uc.mem_write(m.symbols['nes_board_id'], bytes([board]))
    m.peer.delay = 2
    v = m.layout['nes_native_video165']
    rr = m.layout['nes_resident211']
    banks = [({}, bytearray(4096)) for _ in range(2)]
    oam, cgram = bytearray([255])*544, bytearray([255])*512
    images, pages = sha256(), sha256()
    trace = []
    for i, p in enumerate(frames):
        start = len(m.trace)
        assert m.play_frame(i+1) and m.peer.sent == m.peer.retired
        assert words(m, R+rr['active'], 1) == i % 2
        expected = ((p[4][0] >> 5) & 31)+1 if root != BASE and not p[7] else 0
        assert state(m)[0] == expected, (key, i, state(m), expected)
        tx = m.trace[start:]
        bank = banks[i % 2]
        scroll = upload(tx, bank, oam, cgram, pattern)
        for name, data in (('map', bank[1]), ('cgram', cgram), ('oam', oam)):
            assert m.uc.mem_read(video.V+v[name], len(data)) == data, (key, i, name)
        if p[7]:
            raw_control(root, mode, key, board, p, pattern, pins, bank[1])
            images.update(pins)
        else:
            pixels = picture(p, bank, scroll, oam, words(m, video.V+v['objects'], 1))
            if p is parts:
                assert pixels == pins, (key, axis, i, sum(a != b for a, b in zip(pixels, pins)))
            images.update(pixels)
        images.update(cgram)
        pages.update(bank[1])
        e1 = [q for q in tx if q[0] == 225]
        packets = [q for q in e1 if q[2] == 2]
        trace.append([sum(map(len, packets)), len(packets), sum(map(len, e1))])
    assert m.calls.count(0xea) == len(frames)
    return dict(frames=len(frames), pixels_cgram_sha256=images.hexdigest(), maps_sha256=pages.hexdigest(),
                wire_sha256=sha256(b''.join(m.trace)).hexdigest(), trace=trace,
                warm_map_bytes=sum(t[0] for t in trace[2:]), warm_map_packets=sum(t[1] for t in trace[2:]),
                warm_e1_bytes=sum(t[2] for t in trace[2:]))


def run(job):
    version, mode, variant = job
    root = BASE if version == '1432' else OUT/variant
    m = Trial(root, mode, layout(root, mode))
    rows = {}
    for game, scene in SCENES.items():
        edition, trial, key, board = scene
        data = capture(*scene)
        axes = ('capture',) if key in FALLBACK else ('vertical', 'horizontal')
        result = {axis: replay(m, root, mode, key, board, data, axis) for axis in axes}
        rows[game] = dict(source=(source(edition, trial)/key).relative_to(PROBES).as_posix(),
                          board=f'{board:02x}', shared_control=game.endswith('_control'),
                          pins_sha256=sha256(data[2]).hexdigest(), raw_lines=len(data[0][7])//256,
                          runs=result)
        print('PASS', version, mode, game, [r['warm_map_bytes'] for r in result.values()], flush=True)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', action='store_true')
    parser.add_argument('--arm', default=ARM.name)
    args = parser.parse_args()
    assert args.arm.isalnum()
    versions = ('1432',) if args.baseline else ('1432', '1433')
    jobs = [(version, mode) for version in versions for mode in MODES]
    with ProcessPoolExecutor(max_workers=2) as pool:
        results = dict(zip(jobs, pool.map(run, [(*job, args.arm) for job in jobs]), strict=True))
    for version in versions:
        assert results[version, 'debug'] == results[version, 'release']
    if args.baseline:
        return
    prior, current = (results[v, 'debug'] for v in versions)
    totals = {'series': {}, 'shared_controls': {}}
    for game, row in current.items():
        for axis, new in row['runs'].items():
            old = prior[game]['runs'][axis]
            assert old['pixels_cgram_sha256'] == new['pixels_cgram_sha256'], (game, axis)
            if row['raw_lines']:
                assert old == new, game
                continue
            for name, sample in zip(versions, (old, new), strict=True):
                family = 'shared_controls' if row['shared_control'] else 'series'
                total = totals[family].setdefault(axis, {}).setdefault(name, [0, 0, 0])
                for i, field in enumerate(('warm_map_bytes', 'warm_map_packets', 'warm_e1_bytes')):
                    total[i] += sample[field]
    links = {f'{version}-{mode}': sha256((root/mode/'link/src/obj-nes-100/sd2snes.elf').read_bytes()).hexdigest()
             for version, root in zip(versions, (BASE, OUT/args.arm), strict=True) for mode in MODES}
    rejected = json.loads((OUT/'scenes-pins03/index.json').read_bytes())['ten5503']
    assert rejected['words'] == 0 and rejected['groups_from_pins']['groups'] == 33
    report = dict(scope='Archived pins and linked ARM under simulated SPI receipts. Directed pans rotate '
                  'captured BG words and scroll hints, leaving sprites and CHR fixed. Raw controls use '
                  'the cold planner and captured raw pixels. 1413 pins use separate collector replays '
                  '01 and 03. No hardware timing or FPS.',
                  variant=args.arm, excluded_before_arm={'ten5503': rejected},
                  steps=STEPS, columns=['map_bytes', 'map_packets', 'e1_bytes'], debug_equals_release=True,
                  links=links, compared_frames_per_link=sum(r['frames'] for s in current.values()
                                                          for r in s['runs'].values()),
                  unique_captures=len(current), pin_pixels=len(current)*PIXELS, totals_after_two_cold=totals,
                  runs={'1432': prior, '1433': current})
    (OUT/f'scenes-{args.arm}.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print('PASS', totals)


if __name__ == '__main__':
    main()
