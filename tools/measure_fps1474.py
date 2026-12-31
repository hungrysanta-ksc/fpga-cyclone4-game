# SPDX-License-Identifier: MIT
"""Read the three TMNT II 1473 last-RUN traces. ACK timings count presentations, not unique game frames."""
from itertools import accumulate
from pathlib import Path
from statistics import median
import json
import re
import struct
import sys

from decode_cart1155 import decode

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT.parent / 'probes/nes-window1474'


def per_ack(bins):
    # Phase counters overlap transfer and wait counters. Do not sum the categories.
    n = sum(b['frames'] for b in bins)
    return {k: round(sum(b[k] for b in bins) / n, 3)
            for k in ('map_dirty', 'tile_bytes', 'e1_bytes', 'e8_bytes',
                      'receive_ms', 'plan_ms', 'seal_ms')}


def read(directory, index, chip, crc):
    suffix = f' ({index})' if index else ''

    def file(kind, ext):
        return directory / f'nes-{kind}-debug1473{suffix}.{ext}'

    data = bytearray(file('frame', 'bin').read_bytes())
    header = dict(x.split('=', 1) for x in file('game-last', 'txt').read_text().split())
    progress = file('progress', 'txt').read_text().splitlines()
    stop = file('stop', 'bin').read_bytes()
    assert (header['id'], header['crc']) == (chip, crc)
    assert header['start'] == header['stop'] == '1' and header['err'] == header['long'] == '0'
    assert header['menu'] == 'PREPARED_RESET_HELD' and len(stop) == 328
    events = [re.search(r'^DEBUG1473 seq=\d+ stage=(\w+) (\d+)/(\d+)', l).groups()
              for l in progress if l.strip()]
    stages = [ev[0] for ev in events]
    done = len(stages) - 1 - stages[::-1].index('DISPLAY_STOPPED')
    assert stages[done:done + 3] == ['DISPLAY_STOPPED', 'STOP_START', 'STOP_DONE']
    assert stages[-1] == 'MENU_PREPARED' and events[-1][1:] == ('65536', '65536')
    start, _, end = struct.unpack_from('<III', stop)
    assert (start, end) == tuple(map(int, events[done][1:]))
    assert len(data) == 7616 and struct.unpack_from('<I', data, 4)[0] == 1473
    # Use the common trace layout on a copy. No game-specific peak fields are needed.
    struct.pack_into('<I', data, 4, 1430)
    x = decode(data, board=int(chip, 16))
    gaps = x['ack_gaps_ms']
    assert len(gaps) == x['frames'] == int(header['frames']) == sum(b['frames'] for b in x['bins'])
    assert not x['failed'] and not x['truncated'] and x['generation'] == int(header['gen'])
    assert abs(sum(gaps) - x['last_ack_ms']) < 15 and 59500 < x['last_ack_ms'] <= 60000
    assert x['runtime']['result'] == int(header['rt']) == 1
    assert tuple(map(int, header['io'].split('/'))) == (x['runtime']['sent'], x['runtime']['retired'])
    assert [b['start_s'] for b in x['bins']] == list(range(0, 60, 5))
    result = dict(board=chip, crc=crc, edition=1473, generation=x['generation'],
                  last_ack_ms=x['last_ack_ms'], failed=x['failed'], partial=x['partial'],
                  menu=header['menu'], display_runs=stages.count('DISPLAY_STOPPED'),
                  runtime=x['runtime'], waits=x['waits'], phases=x['phases'], traffic=x['transfers'])
    for sec in (20, 60):
        g = [v for t, v in zip(accumulate(gaps), gaps) if sec == 60 or t < sec * 1000]
        result[str(sec)] = dict(ack=len(g), fps=round(len(g) / sec, 3), over60=sum(v > 60 for v in g),
                                median_ms=round(median(g), 3), worst_ms=max(g))
    result['worst_at_s'] = round(sum(gaps[:gaps.index(max(gaps)) + 1]) / 1000, 3)
    result['bins'] = [dict(b, fps=b['frames'] / 5) for b in x['bins']]
    result['per_ack'] = per_ack(x['bins'])
    return result



def main(directory):
    measured = {}
    for i, name in [(2,'tmnt1'),(3,'tmnt2'),(6,'tmnt_play')]:
        row = read(directory, i, 'a2', '1f590c8c')
        data = (directory/f'nes-frame-debug1473 ({i}).bin').read_bytes()
        times = struct.unpack_from(f"<{row['60']['ack']}H", data, 3008)
        assert abs(sum(times)*2048/84000 - row['last_ack_ms']) < 15
        row['overlaps'] = {}
        for lo,hi in ((0,60),(18,21),(50,60)):
            window = row['overlaps'][str(lo)] = dict(stop_s=hi,ack=0,at_least_500ms=[])
            for n,(gap,t) in enumerate(zip(times,accumulate(times)),1):
                start,end = (t-gap)*2048/84000, t*2048/84000
                if lo*1000 <= end < hi*1000:
                    window['ack'] += 1
                if end-start >= 500 and end>lo*1000 and start<hi*1000:
                    window['at_least_500ms'].append([n, round(start,2), round(end,2), round(end-start,2)])
        measured[name]=row
    (OUT/'measured.json').write_text(json.dumps(measured,indent=2))


if __name__=='__main__':
    main(Path(sys.argv[1]) if len(sys.argv)>1 else Path.home()/'Downloads')
