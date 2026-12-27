# SPDX-License-Identifier: MIT
"""Local no-input late scene. Run with 'counts', 'matrix' or 'test odd 27000 front'.

Preserve both bank histories back to 3454/3455. The display index is a
PC reference, not a mapping to an individual board ACK or wall-clock time.
Counts use the linked ARM. The matrix changes the consumer fixture only.
The original E0, E8 and input schedule stays fixed in this sensitivity test.
"""
import json
import re
import sys
from struct import pack
from unittest.mock import patch

import late_fps1420 as source
import replay_fps1422 as previous
from stream_fps1417 import decode, run, stats

OUT = previous.OUT.parent / 'nes-window1423/late'
START = {'even': 3458, 'odd': 3459}


def scene(name):
    return source.late(START[name], 30)


def palette(tx):
    positions = [i for i, p in enumerate(tx) if p[:3] == b'\xe1\x02\x03']
    if [len(tx[i])-19 for i in positions] != [240, 240, 32]:
        return [], b''
    assert [int.from_bytes(tx[i][11:13], 'little') for i in positions] == [0, 240, 480]
    return positions, b''.join(tx[i][17:-2] for i in positions)


def counts(name, root=previous.ARM, mode='debug'):
    inputs = scene(name)
    before = run(previous.BASE, inputs, mode=mode)
    after = run(root, inputs, mode=mode)
    records = []
    for i, (old, new) in enumerate(zip(before, after, strict=True)):
        tx, calls = new
        if root == previous.ARM:
            assert old == new, (name, i)
        if i < 2:
            continue
        k = START[name] + (i-2)*2
        st = stats(tx, calls)
        slots = decode(tx)
        positions, cg = palette(tx)
        assert cg or root != previous.ARM
        bulk = [p for p in tx if p[:2] == b'\xe1\x07']
        sizes = [int.from_bytes(p[15:17], 'little') for p in bulk]
        assert sum(sizes) == sum(32 if obj else 16 for obj, slot in slots)
        record = dict(frame=k, pc_seconds=round(k/60.0988, 5),
                      source_obj=len(source.frame(k)[2]), **st,
                      bg_slots=[s for obj, s in slots if not obj],
                      obj_slots=[s for obj, s in slots if obj],
                      tile_dma_bytes=sizes,
                      palette_bytes=[len(tx[i])-19 for i in positions],
                      cgram_zero_tail=bool(cg) and not any(cg[384:]),
                      d1=calls.count(0xd1), d2=calls.count(0xd2),
                      e1_bytes=sum(len(p) for p in tx if p[0] == 225),
                      e9_bytes=sum(len(p) for p in tx if p[0] == 233))
        records.append(record)
    assert len(records) == 30
    if root == previous.ARM:
        for hold in (17000, 27000, 33000):
            def read(version):
                return json.loads((previous.OUT/f'{name}-{version}_spi-{hold}-16.json').read_text())
            a, b = read('steady'), read('tight')
            assert a == b, (name, hold)
            for item, timing in zip(records, b, strict=True):
                item[str(hold)] = {key: timing[key] for key in
                                   ('vb', 'ack', 'tile_last', 'seal', 'wait_vblank', 'dma_complete')}
    return records


def repartition(tx, policy):
    # Same three E1 heads, sequence numbers, payload content and total
    # expanded size. The consumer reads E1 interiors only. SPI CRCs are
    # omitted by this fixture; the original ARM sender is unmodified.
    indices, cg = palette(tx)
    if not indices or policy == 'base':
        return
    cuts = {'front': (32, 240, 240), 'tail': (240, 144, 128),
            'middle': (144, 240, 128), 'split': (128, 192, 192)}[policy]
    start = 0
    restored = bytearray()
    for i, n in zip(indices, cuts, strict=True):
        p = tx[i]
        payload = cg[start:start+n]
        compress = policy in ('tail', 'middle') and payload == payload[:2]*(n//2)
        if compress:
            payload = payload[:2]
        header = bytes((225, 4 if compress else 2)) + p[2:11]
        tx[i] = header + pack('<HHH', start, len(payload), n if compress else 0) + payload + bytes(2)
        restored.extend(payload*(n//2 if compress else 1))
        start += n
    assert bytes(restored) == cg


def test(name, hold, policy):
    """Supply the original ARM trace with adjusted E1 delivery times to Mesen."""
    cpu = previous.cpu
    delta = []
    original_run = cpu.cpu.run
    root = previous.ARM

    class Measured(cpu.Trial):
        def play_frame(self, g):
            low = len(self.trace)
            assert super().play_frame(g)
            tx = self.trace[low:]
            lengths = [len(p) for p in tx if p[0] == 225]
            if g > 2:
                repartition(tx, policy)
            self.trace[low:] = tx
            delta.extend(len(p)-n for p, n in zip((p for p in tx if p[0] == 225), lengths, strict=True))
            return True

    def consume(*args, instrument, **kwargs):
        def adjust(lua):
            text = instrument(lua)
            match = re.search(r'local times=\{([0-9,]+)\}', text)
            ticks = map(int, match.group(1).split(','))
            # Preserve E0/E8 polling, 4 credits and all dependencies.
            # The per-packet SPI correction is rounded to one master clock.
            new = [t + round(change*8/5.25*21.47727) for t, change in zip(ticks, delta, strict=True)]
            assert min(new) > 0
            return text[:match.start(1)] + ','.join(map(str, new)) + text[match.end(1):]
        return original_run(*args, instrument=adjust, **kwargs)

    with patch.multiple(previous, OUT=OUT, root=lambda key: root, scenes=scene), \
            patch.object(cpu, 'Trial', Measured), patch.object(cpu.cpu, 'run', consume):
        rows = previous.one((name, policy+'_spi', hold, 16))
    assert len(rows) == 30
    if policy == 'base' and hold in (17000, 27000, 33000):
        assert rows == json.loads((previous.OUT/f'{name}-tight_spi-{hold}-16.json').read_text())
    print(name, hold, policy, sum(r['vb'] for r in rows), round(sum(r['ack'] for r in rows), 4),
          [(START[name]+2*i, r['vb']) for i, r in enumerate(rows) if 3484 <= START[name]+2*i <= 3497])
    return rows


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    if sys.argv[1:] == ['counts']:
        for name in START:
            rows = counts(name)
            (OUT/f'{name}-counts.json').write_text(json.dumps(rows, indent=2))
            print(name, len(rows), sum(row['bulk'] for row in rows), sum(row['e8'] for row in rows))
    elif sys.argv[1:] == ['matrix']:
        from concurrent.futures import ProcessPoolExecutor
        jobs = [(phase, t, variant) for t in (27000, 25000, 23000, 17000)
                for variant in ('base', 'front') for phase in START]
        with ProcessPoolExecutor(3) as pool:
            futures = [pool.submit(test, *job) for job in jobs]
            for job, future in zip(jobs, futures, strict=True):
                print(job, sum(r['vb'] for r in future.result()), flush=True)
    else:
        action, phase, wait, variant = sys.argv[1:]
        assert action == 'test' and phase in START and variant in ('front', 'tail', 'middle', 'split', 'base')
        test(phase, int(wait), variant)
