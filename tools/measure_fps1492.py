# SPDX-License-Identifier: MIT
"""Attach 1492 BUILDING final display measurements to the existing package report."""
import hashlib
import itertools
import json
import re
import struct
import sys
from pathlib import Path


def measure(folder, i):
    tail = f' ({i})' if i else ''
    hashes = {}

    def raw(kind, ext='txt'):
        data = (folder / f'nes-{kind}-debug1492{tail}.{ext}').read_bytes()
        hashes[kind] = hashlib.sha256(data).hexdigest()
        return data

    b = raw('frame', 'bin')
    stop = raw('stop', 'bin')
    last = dict(x.split('=', 1) for x in raw('game-last').decode().split())
    events = re.findall(r'DEBUG1492 seq=\d+ stage=(\w+) (\d+)/(\d+) elapsed_ms=\d+', raw('progress').decode())
    j = max(k for k, event in enumerate(events) if event[0] == 'DISPLAY_STOPPED')
    assert [e[0] for e in events[j-1:j+3]] == ['DISPLAY_NEXT', 'DISPLAY_STOPPED', 'STOP_START', 'STOP_DONE']
    assert len(stop) == 328 and tuple(map(int, events[j][1:])) == struct.unpack_from('<III', stop)[::2]
    assert events[-1] == ('MENU_PREPARED', '65536', '65536') and last['menu'] == 'PREPARED_RESET_HELD'
    assert last['crc'] == 'dbb3bc30' and last['id'] == '98' and last['ack'] == '00'
    assert last['start'] == last['rt'] == last['stop'] == last['base'] == '1'
    assert last['rx'] == last['err'] == last['e8reason'] == '0'
    magic, version, n, ack, dwt, fail, partial, gen = struct.unpack_from('<8I', b)
    assert len(b) == 7616 and magic == 0x3531425a and version == 1492 and dwt
    assert 1 < n <= 2016 and n == gen == int(last['frames']) == int(last['gen'])
    assert not fail and partial == 1 and 5990 <= ack <= 6000
    tx, rx = map(int, last['io'].split('/'))
    # The deadline can interrupt planning with up to four outstanding packets.
    # Keep the exact local status, and exclude the unfinished generation.
    assert (last['video'], last['plan'], last['sink'], tx-rx) == (
        ('13', '2', '0', 4) if i == 2 else ('0', '0', '2', 1))
    gaps = [v*2048/84000 for v in struct.unpack_from(f'<{n}H', b, 3008)]
    times = list(itertools.accumulate(gaps))
    assert abs(times[-1]-ack*10) < 15 and sum(t >= 30000 for t in times) == int(last['w2'])
    bins = [struct.unpack_from('<23I', b, 464+92*k) for k in range(12)]
    assert sum(h[0] for h in bins) == n and all(h[12] == 16*(h[11]+h[14]) for h in bins)
    phases = [struct.unpack_from('<9I', b, 392+36*k) for k in range(2)]
    over60 = sum(g > 60 for g in gaps)
    assert sum(p[0] for p in phases) == n and phases[1][0] == over60
    return dict(run=i+1, mode='idle' if i == 2 else 'move_attack', hashes=hashes,
                crc=last['crc'], frames=n, fps=round(n/60, 4), over60=over60,
                over45=sum(g > 45 for g in gaps), max_ms=round(max(gaps), 3),
                max_after_first_two_ms=round(max(gaps[2:]), 3),
                last_ack_ms=ack*10, seal_ack_ms=round(sum(p[7] for p in phases)*256/84000/n, 3),
                e1_bytes_per_frame=round(sum(h[9] for h in bins)/n, 3),
                failed=fail, partial=partial, outstanding=tx-rx, stop_menu=True,
                terminal={k:last[k] for k in ('rt', 'err', 'video', 'plan', 'sink', 'flags', 'ack')})


if __name__ == '__main__':
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home()/'Downloads'
    path = Path(__file__).resolve().parents[1]/'analysis/nes-fps1492.json'
    report = json.loads(path.read_text(encoding='utf-8'))
    assert report['edition'] == 1492
    runs = report['physical1492'] = [measure(folder, i) for i in range(3)]
    for row in runs:
        print({k:v for k,v in row.items() if k != 'hashes'})
    path.write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8', newline='\n')
