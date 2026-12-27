# SPDX-License-Identifier: MIT
"""Run the linked 1430 ARM in a delayed SPI peer with both alternating maps."""
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from hashlib import sha256
import json
from unittest.mock import patch

import measure_fps1427 as video
from prepare_fps1430 import ARM, BASE, MODES
from series_fps1429 import extra, seq
from wire_galaga1304 import R, Trial, words

BOARDS = {
    'cs1': (0x81, 0x94, 0x9b, 0xae, 0xaf),
    'mn4': (0x97, 0x98, 0x9e, 0xa7),
    'axd': (0x82, 0x9d, 0xa4, 0xad, 0xb0),
}
ACTIVE = {b for profiles in BOARDS.values() for b in profiles}
WIDE = (0x90, 0x9c, 0xa3, 0xb7, 0xbc)
# First two frames fill the banks. Repeat after each move to require
# one stale-bank repair and then no further map traffic.
HINTS = (0, 0, 29, 29, 29, 0, 0, 0, 4, 5, 30, 31, 29, 0, 29)
BIAS = (0, 0, 2, 2, 2, 0, 0, 0, 0, 0, 0, 0, 0, -2, 0)


@lru_cache(None)
def data():
    with extra():
        parts, pattern, rgb = seq.source(2006)
    assert (parts[4][0] >> 5) & 31 == 0 and parts[1] == list(range(224))
    return parts, pattern, rgb


def sample(i):
    src, pattern, rgb = data()
    parts = src[:]
    raster = parts[4] = src[4][:]
    raster[0] |= HINTS[i] << 5
    if i >= 8:
        # Split at a complete tile-row boundary. Vary only destination
        # hints; fetched tags, attributes, X fine scroll and pixels stay put.
        for y in range(112, 224):
            raster[y] ^= (1 << 10) | 3
    return parts, pattern, rgb


def negative(name):
    parts = sample(2)[0]
    if name == 'exception':
        parts[3] = [((parts[0][1] & 16383) << 19) | (1 << 6)]
    elif name == 'raw':
        parts[4][104] = 1 << 49
        parts[7] = list(range(64)) * 4
    elif name == 'backdrop':
        parts[4][104] = 0
    elif name == 'compact':
        # 56 alternating groups of four lines require the overflow retry.
        # Two distinct identity maps suffice on the second pass.
        rows = [parts[0][i:i+33] for i in range(0, len(parts[0]), 33)]
        parts[0] = rows[0] + next(row for row in rows if row != rows[0])
        parts[1] = [8 * ((y // 4) & 1) + y % 4 for y in range(224)]
    elif name != 'ordinary':
        raise ValueError(name)
    return parts


@lru_cache(None)
def layout(root, mode):
    return video.layout(root, mode)


def start(m, board, frames):
    # These five controls require header 2236 and attributes at bits 17:16.
    if board in WIDE:
        frames = [[[(cell & 16383) | ((cell >> 14) << 16) for cell in p[0]], *p[1:]]
                  for p in frames]
    m.restart([video.blocks(p, wide=board in WIDE, generation=g) for g, p in enumerate(frames, 1)])
    m.uc.mem_write(m.symbols['nes_board_id'], bytes([board]))
    rr = m.layout['nes_resident211']
    assert not words(m, R + rr['prev1429'], 1)
    assert not words(m, R + rr['bias1429'], 1)


def state(m):
    rr = m.layout['nes_resident211']
    return tuple(words(m, R + rr[k], 1) for k in ('prev1429', 'bias1429'))


ANCHORED = (0, 0, 2, 2, 2, 0, 0, 0, 28, 28, 2, 2, 3, 1, 3)


def check_active(m, board):
    v = m.layout['nes_native_video165']
    rr = m.layout['nes_resident211']
    banks = [({}, bytearray(4096)) for _ in range(2)]
    oam, cgram = bytearray([255])*544, bytearray([255])*512
    start(m, board, [sample(i)[0] for i in range(len(HINTS))])
    map_wire = []
    for i, (hint, bias) in enumerate(zip(HINTS, BIAS if board in (0x81, 0xa7) else ANCHORED, strict=True)):
        at = len(m.trace)
        assert m.play_frame(i+1)
        tx = m.trace[at:]
        assert state(m) == (hint+1, bias & 255), (board, i, state(m))
        assert words(m, R + rr['active'], 1) == i % 2
        bank = banks[i % 2]
        scroll = video.upload(tx, bank, oam, cgram, data()[1])
        for name, payload in (('map', bank[1]), ('oam', oam), ('cgram', cgram)):
            assert m.uc.mem_read(video.V + v[name], len(payload)) == payload, (board, i, name)
        # The effective first line must land at the predicted physical row.
        assert (int.from_bytes(scroll[3:5], 'little') + 1) & 255 == (hint+bias)*8 & 255
        video.picture(i, bank, scroll, cgram, oam, words(m, video.V + v['objects'], 1))
        map_wire.append(sum(len(p) for p in tx if p[0] == 225 and p[2] == 2))
    for i in (2, 5):
        assert map_wire[i] and map_wire[i+1] and not map_wire[i+2], (board, map_wire)
    assert m.calls.count(0xea) == len(HINTS)
    return dict(map_wire=map_wire, trace_sha256=sha256(b''.join(m.trace)).hexdigest())


def rejected(m, board):
    frames = [sample(i)[0] for i in range(3)]
    for fault in ('stop', 'identity'):
        start(m, board, frames)
        assert m.play_frame(1) and m.play_frame(2)
        before = m.trace[:]
        m.cut = fault
        assert not m.play_frame(3)  # Trial verifies invalidation of both banks.
        start(m, board, frames)
        assert m.play_frame(1) and m.play_frame(2) and m.trace == before
        assert m.play_frame(3) and state(m) == (30, 2)


def fallback(m, old, board, name):
    parts = negative(name)
    for runner in (old, m):
        start(runner, board, [parts])
        try:
            assert runner.play_frame(1) and state(runner) == (0, 0)
        except AssertionError as error:
            raise AssertionError((hex(board), name, '1429' if runner is old else '1430')) from error
        if name == 'compact':
            assert words(runner, video.V + runner.layout['nes_native_video165']['groups'], 1) == 2
    assert old.trace == m.trace and old.calls == m.calls, (board, name)
    return sha256(b''.join(m.trace)).hexdigest()


def reentry(m, board, names):
    # Cross a scroll wrap, interrupt the sequence without STOP, then
    # return through the other edge and repopulate both physical banks.
    v=m.layout['nes_native_video165']
    banks=[({},bytearray(4096)) for _ in range(2)]
    oam,cgram=bytearray([255])*544,bytearray([255])*512
    sequence=[]
    for name in names:
        # Flip the bank on which fallback happens in successive groups.
        sequence.extend((0,1,2,name,5,6,7))
    frames=[]
    for step in sequence:
        if isinstance(step,str):
            parts=negative(step)
            parts[4][0]=(parts[4][0]&~(31<<5)) | (9<<5)
            frames.append(parts)
        else:
            frames.append(sample(step)[0])
    start(m,board,frames)
    for i,step in enumerate(sequence):
        at=len(m.trace)
        assert m.play_frame(i+1), (board,i,step)
        cold=isinstance(step,str)
        expected=(30,2) if cold or step==2 else (1,0)
        assert state(m)==expected, (board,i,step,state(m))
        bank=banks[i%2]
        scroll=video.upload(m.trace[at:],bank,oam,cgram,data()[1])
        assert m.uc.mem_read(video.V+v['map'],4096)==bank[1]
        if not cold:
            video.picture(step,bank,scroll,cgram,oam,words(m,video.V+v['objects'],1))
    return dict(frames=len(sequence),fallback=len(names),verified_after=3*len(names))


def run(job):
    mode, boards = job
    m = Trial(ARM, mode, layout(ARM, mode))
    old = Trial(BASE, mode, layout(BASE, mode))
    result = {}
    for board in boards:
        row = {}
        if board in ACTIVE:
            with patch.object(video, 'source', sample):
                row.update(check_active(m, board))
            rejected(m, board)
            names = ['exception', 'raw', 'backdrop']
            if board in (0x97, 0x98):
                names.append('compact')
            with patch.object(video, 'source', sample):
                row['reentry']=reentry(m,board,names)
        else:
            names = ['ordinary']
        row['fallback_1429'] = {name: fallback(m, old, board, name) for name in names}
        result[f'{board:02x}'] = row
    print('PASS', mode, [f'{b:02x}' for b in boards], flush=True)
    return mode, result


def main():
    other = tuple(b for b in range(0x7c, 0xc5) if b not in ACTIVE)
    assert len(ACTIVE) == 14 and len(other) == 59
    jobs = [(mode, boards) for mode in MODES for boards in (*BOARDS.values(), other)]
    report = {mode: {} for mode in MODES}
    with ProcessPoolExecutor(4) as pool:
        for mode, rows in pool.map(run, jobs):
            report[mode].update(rows)
    assert report['debug'] == report['release'] and len(report['debug']) == 73
    links = {f'{root.name}-{mode}': sha256((root/mode/'link/src/obj-nes-100/sd2snes.elf').read_bytes()).hexdigest()
             for root in (BASE, ARM) for mode in MODES}
    summary = dict(active=sorted(ACTIVE), hints=HINTS, bias=BIAS, anchored=ANCHORED, links=links,
                   per_mode=dict(pictures=len(ACTIVE)*len(HINTS), pixels=len(ACTIVE)*len(HINTS)*57344,
                                 map_bytes=len(ACTIVE)*len(HINTS)*4096, stop_and_restart=14,
                                 identity_and_restart=14, fallback=14*3+2, excluded_routes=len(other)),
                   scope='Shared 2006 Mesen image, directed Y and split X hints, synthetic exceptions, raw, backdrop and compact overflow. Linked ARM with simulated credits and ACKs, no per-board ROM, RTL or timing claim.',
                   equal_modes=True, profiles=report['debug'])
    (ARM/'ring.json').write_text(json.dumps(summary, indent=2)+'\n')
    print('PASS 1430 ring', summary['per_mode'])


if __name__ == '__main__':
    main()
