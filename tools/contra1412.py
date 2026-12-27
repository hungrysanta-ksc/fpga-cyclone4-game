# SPDX-License-Identifier: MIT
"""Rebuild the two Contra no-input baseline runs from private 1412 logs."""
import argparse
import hashlib
import json
import re
import struct
from itertools import accumulate
from pathlib import Path
from statistics import mean
from zlib import crc32

from decode_cart1155 import ack_cycles, decode
from report_fps1368 import summary

HZ = 84_000_000
ROM_SHA = '26541a5550ee22deeb3d5484e4a96130219b58cff74d068fb1eb6567fa5e5519'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_run(folder, index, crc):
    raw = {}
    for tag in ('game-last', 'progress', 'frame', 'stop'):
        ext = 'bin' if tag in ('stop', 'frame') else 'txt'
        raw[tag] = (folder / f'nes-{tag}-debug1412 ({index}).{ext}').read_bytes()
    last = dict(item.split('=', 1) for item in raw['game-last'].decode('ascii').split())
    require(last['id'] == 'a4' and last['crc'] == crc, 'ROM or board mismatch')
    require(all(last[k] == '1' for k in ('start', 'stop', 'base', 'rt')), 'incomplete run')
    require(all(last[k] == '0' for k in ('err', 'rom', 'rx', 'video')), 'execution failure')
    require(last['menu'] == 'PREPARED_RESET_HELD', 'menu not ready')
    stages = re.findall(r'DEBUG1412 seq=(\d+) stage=(\w+) (\d+)/(\d+) elapsed_ms=(\d+)',
                        raw['progress'].decode('ascii'))
    require([int(s[0]) for s in stages] == list(range(len(stages))), 'invalid progress sequence')
    keys = ('DISPLAY_NEXT', 'DISPLAY_STOPPED', 'STOP_START', 'STOP_DONE', 'BASE_DONE',
            'MENU_PREPARED')
    marks = [s for s in stages if s[1] in keys]
    require([s[1] for s in marks] == list(keys), 'incomplete STOP or multiple RUNs')
    times = {s[1]: int(s[4]) for s in marks}
    span = times['DISPLAY_STOPPED'] - times['DISPLAY_NEXT']
    require(60000 <= span < 65000 and list(times.values()) == sorted(times.values()), 'RUN span')
    stop = raw['stop']
    require(len(stop) == 328 and stop[-4:] == b'\1\1\1\0', 'STOP result')
    first, before, after = struct.unpack_from('<III', stop)
    require(0 < first <= before <= after and (first, after) == tuple(map(int, marks[1][2:4])),
            'mismatched STOP counters')

    data = raw['frame']
    require(struct.unpack_from('<I', data, 4)[0] == 1412, 'wrong firmware')
    d = decode(data, board=0xa4)
    n, gen = int(last['frames']), int(last['gen'])
    require(d['frames'] == n and d['generation'] == gen and gen >= n > 1, 'frame ledger')
    require(d['failed'] == 0 and d['partial'] and struct.unpack_from('<I', data, 1568+1392)[0] == 6000,
            '60 s guard')
    rt, tx = d['runtime'], d['transfers']
    require(rt['result'] == rt['ack_status'] == 1 and
            not any(rt[k] for k in ('receiver_error', 'video_error', 'window_error', 'sink_error',
                                    'plan_error', 'plan_generation', 'records', 'ending')), 'RUN result')
    require(tx['D1']['calls'] == tx['D2']['calls'] > n and
            tx['D3']['calls'] == d['phases']['plan']['calls'] == d['phases']['seal']['calls'] ==
            tx['EA']['calls'] == n and rt['sent'] == rt['retired'] == tx['E1']['calls'], 'credits')
    op, section, _, serial, generation = struct.unpack('<BBHIH', bytes.fromhex(rt['last']))
    require((op, section, serial, generation) == (3, 0, n, gen), 'last SEAL')
    gaps = ack_cycles(data, n, 1412)
    ends = list(accumulate(gaps))
    require(not d['truncated'] and len(ends) == n and min(gaps) > 0, 'incomplete ACK history')
    require(59.9 * HZ <= ends[-1] <= 60 * HZ and
            abs(ends[-1] / 84000 - d['last_ack_ms']) < 11, 'last ACK')
    cadence = summary(d)
    cadence.update(over45=sum(v > 45 * 84000 for v in gaps[1:]),
                   over100=sum(v > 100 * 84000 for v in gaps[1:]))
    windows = {}
    for a, b in [(0, 1), (1, 30), (30, 60), (15, 25)] + [(i, i+5) for i in range(0, 60, 5)]:
        count = sum(a * HZ <= t < b * HZ for t in ends)
        windows[f'{a}-{b}'] = dict(frames=count, fps=round(count/(b-a), 5))
    require(windows['1-30']['frames'] == int(last['w1']) and
            windows['30-60']['frames'] == int(last['w2']), 'window counters')

    # Do not equate capture generation with displayed serial or infer a
    # particular FPGA stall reason from a D0 poll on the AXD image.
    long_gaps = []
    for i, gap in enumerate(gaps):
        if i == 0 or gap <= 150 * 84000:
            continue
        p = next(p for p in d['peaks'] if p['frame'] == i+1)
        require(abs(p['gap_ms'] - gap/84000) < .025, 'inconsistent peak')
        long_gaps.append(dict(ack_seconds=round(ends[i]/HZ, 6), **p))
    return dict(file_index=index, frames=n, generation=gen, fps=round(n/60, 5),
                last_ack_s=round(ends[-1]/HZ, 6), display_span_ms=span,
                stop=True, base=True, menu=last['menu'], progress_ms=times,
                execution_errors=int(last['err']), failed_displays=d['failed'],
                cadence=cadence, windows=windows, over150ms=long_gaps,
                phase_ms={k: v['total_ms'] for k, v in d['phases'].items()},
                transfers={k: tx[k] for k in ('D0', 'D1', 'D2', 'D3', 'E0', 'E1', 'E8', 'E9', 'EA')},
                raw_sha256={k: hashlib.sha256(v).hexdigest() for k, v in raw.items()})


def baseline(rom_path, directory):
    rom = rom_path.read_bytes()
    require(hashlib.sha256(rom).hexdigest() == ROM_SHA, 'wrong Contra ROM')
    crc = f'{crc32(rom):08x}'
    runs = [read_run(directory, index, crc) for index in (4, 5)]
    require(runs[0]['raw_sha256']['frame'] != runs[1]['raw_sha256']['frame'], 'duplicate runs')
    return dict(edition=1412, game='Contra (U) [!]', board='a4', mapper=2, crc=crc, sha256=ROM_SHA,
                scope='No input per player. 60 s from RUN. Count final display ACKs only. '
                      'Cadence excludes the first ACK. Phase and transfer counters overlap.',
                fps=round(mean(r['frames'] for r in runs)/60, 5), runs=runs)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rom', type=Path)
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    print(json.dumps(baseline(args.rom, args.directory), indent=2))
