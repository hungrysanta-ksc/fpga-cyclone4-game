# SPDX-License-Identifier: MIT
"""Compare Contra's two verified 1412 runs to subsequent 60-second captures.

python tools/metrics_fps1414.py --output analysis/nes-cost1414.json
python tools/metrics_fps1414.py --edition 1414 --indices 0 1 2
python tools/metrics_fps1414.py --edition 1415 --indices 0 1 2
python tools/metrics_fps1414.py --edition 1416 --indices 0 1 2
python tools/metrics_fps1414.py --edition 1417 --indices 0 1 2
python tools/metrics_fps1414.py --edition 1418 --indices 0 1 2 3
python tools/metrics_fps1414.py --edition 1419 --indices 0 1 2 3
python tools/metrics_fps1414.py --edition 1420 --indices 0 1 2 3
python tools/metrics_fps1414.py --edition 1421 --indices 0 1 2 3
python tools/metrics_fps1414.py --edition 1422 --indices 0 1 2 3 4 --output analysis/nes-hardware1422.json
python tools/metrics_fps1414.py --edition 1423 --indices 0 1 2 3 --output analysis/nes-hardware1423.json
"""
import argparse
import hashlib
import json
import re
import struct
from bisect import bisect_left
from collections import Counter
from itertools import accumulate
from pathlib import Path
from statistics import mean

from contra1412 import HZ, require
from decode_cart1155 import ack_cycles, decode
from report_fps1368 import summary


ANALYSIS = Path(__file__).resolve().parents[1] / 'analysis'
WINDOWS = ((0, 60), (0, 10), (10, 15), (15, 25), (45, 50))
OPS = 'D0 D1 D2 D3 E0 E1 E8 E9 EA'.split()


def window(d, gaps, ends, start, stop):
    indices = [i for i, t in enumerate(ends) if HZ * start <= t < HZ * stop]
    intervals = [gaps[i] for i in indices if i > 0]
    # ACK time is quantized. This describes approximate cadence only.
    cadence = Counter(round(x * 60 / HZ) for x in intervals)
    bins = [b for b in d['bins'] if start <= b['start_s'] < stop]
    def total(key):
        return sum(b[key] for b in bins)
    n = total('frames')
    require(n > 0 and intervals, 'empty measurement window')
    # The D0 counter includes response checks. Keep it and E0/E8 out of
    # the fixed-length wire comparison as their counts depend on timing.
    inbound = total('ingress_bytes') - 8 * total('d0_calls')
    require(inbound >= 0 and total('e8_bytes') % 20 == 0, 'transfer lengths')
    payload = inbound + total('e1_bytes') + total('e9_bytes')
    costs = {k: total(k) for k in ('receive_ms', 'plan_ms', 'seal_ms', 'tile_bytes',
                                    'map_dirty', 'd0_calls', 'queue_e0', 'display_e0',
                                    'e1_bytes', 'e9_bytes')}
    costs.update(d1_d2_d3_bytes=inbound, e8_calls=total('e8_bytes') // 20)
    wire = payload * 8_000 / 2_625_000
    costs.update(wire_2625_ms=wire, wire_5250_ms=wire / 2)
    return dict(acks=len(indices), fps=round(len(indices) / (stop - start), 5),
                max_gap_ms=round(max(intervals) * 1000 / HZ, 4),
                over70=sum(x > HZ * .070 for x in intervals),
                approx_vblank_counts=dict(sorted(cadence.items())), frame_starts=n,
                per_start={k: round(v / n, 4) for k, v in costs.items()})


def check_windows(ends, last, last_ms):
    # displayed_window uses elapsed 10 ms ticks, while the ledger stores
    # truncated DWT endpoints. Require ONE start phase for both boundaries,
    # the final tick and the 60 s cutoff. Never shift the measured intervals.
    n = len(ends)
    j = n - int(last['w2'])
    i = j - int(last['w1'])
    require(0 < i < j < n, 'ACK partition')
    tick = HZ // 100
    final = last_ms * (HZ // 1000)
    low = max(0, HZ - ends[i], 30 * HZ - ends[j], final - ends[-1])
    high = min(tick, HZ - ends[i-1], 30 * HZ - ends[j-1],
               final + tick - ends[-1], 60 * HZ - ends[-1])
    require(low < high, 'ACK window counters')
    return dict(first_second=i, w1=j-i, w2=n-j,
                possible_start_phase_ms=[round(x * 1000 / HZ, 5) for x in (low, high)])


def focus(gaps, ends, edition=1415):
    # Keep the ACK clock independent from the simulator's NES frame indices.
    result = {}
    regions = [(15, 25), (58, 59)]
    if edition >= 1416:
        regions.extend([(10, 11), (38, 39), (49, 50), (45, 50), (55, 60)])
    if edition >= 1419:
        regions.extend([(57, 58), (57, 59)])
    if edition >= 1421:
        regions.extend([(10.5, 11.5), (49, 51)])
    if edition >= 1423:
        regions.extend([(40, 45), (57.95, 58.09), (58.09, 58.23)])
    for a, b in regions:
        indices = range(max(1, bisect_left(ends, a * HZ)), bisect_left(ends, b * HZ))
        require(len(indices) > 0, 'empty ACK sample')
        peak = max(indices, key=gaps.__getitem__)
        counts = Counter(round(gaps[i] * 60 / HZ) for i in indices)
        result[f'{a}-{b}'] = dict(acks=len(indices), approx_two=counts[2], approx_three=counts[3],
                                   approx_four_plus=sum(n for k, n in counts.items() if k >= 4),
                                   max_ms=round(1000 * gaps[peak] / HZ, 4),
                                   ending_s=round(ends[peak] / HZ, 6))
    return result


def transition_ledger(gaps, samples):
    # Slot 0 anchors the comparison, including 1419 runs where only slots
    # 0..6 had detailed timing. Use every ACK for cumulative duration.
    first = samples[0]['frame'] - 1
    require(first > 0 and sorted(samples) == list(range(len(samples))) and
            all(p['frame'] == first + i + 1 for i, p in samples.items()),
            'nonconsecutive transition receipts')
    ten = gaps[first:first+10]
    require(len(ten) == 10, 'missing tenth ACK')
    return dict(first_frame=first+1, detailed=len(samples),
                cumulative_ms=[round(c * 1000 / HZ, 4) for c in accumulate(ten)],
                gap_ms=[round(c * 1000 / HZ, 4) for c in ten],
                wire_to_ack_ms=[samples[i]['wire_to_ack_ms'] for i in range(len(samples))])


def read_ledger(directory, edition, index, *, board, crc):
    suffix = f' ({index})' if index else ''
    logs = {tag: (directory / f'nes-{tag}-debug{edition}{suffix}.{ext}').read_bytes()
            for tag, ext in [('frame', 'bin'), ('stop', 'bin'), ('game-last', 'txt'), ('progress', 'txt')]}
    digests = {k: hashlib.sha256(v).hexdigest() for k, v in logs.items()}
    if edition == 1412:
        # Reuse the exact four-file identities validated in contra1412.py.
        baseline = json.loads((ANALYSIS / 'nes-contra1412.json').read_bytes())
        require(any(r['file_index'] == index and r['raw_sha256'] == digests
                    for r in baseline['runs']), 'not a recorded 1412 run')
    last = dict(e.split('=', 1) for e in logs['game-last'].decode('ascii').split())
    require(last['id'] == f'{board:02x}' and last['crc'] == f'{crc:08x}', 'wrong board or ROM')
    require(all(last[k] == '1' for k in ('start', 'stop', 'rt', 'base')) and
            last['menu'] == 'PREPARED_RESET_HELD' and last['err'] == last['rom'] == '0',
            'incomplete run or error')
    stop = logs['stop']
    require(len(stop) == 328 and stop[-4:] == bytes([1, 1, 1, 0]), 'STOP')
    first, before, after = struct.unpack_from('<III', stop)
    keys = ('DISPLAY_NEXT', 'DISPLAY_STOPPED', 'STOP_START', 'STOP_DONE', 'BASE_DONE', 'MENU_PREPARED')
    rows = re.findall(fr'DEBUG{edition} seq=(\d+) stage=(\w+) (\d+)/(\d+) elapsed_ms=(\d+)',
                      logs['progress'].decode('ascii'))
    marks = [row for row in rows if row[1] in keys]
    times = [int(row[-1]) for row in marks]
    require([int(row[0]) for row in rows] == list(range(len(rows))) and
            tuple(row[1] for row in marks) == keys and times == sorted(times) and
            60_000 <= times[1] - times[0] < 65_000 and 0 < first <= before <= after and
            (first, after) == tuple(map(int, marks[1][2:4])), 'RUN/STOP sequence')
    data = logs['frame']
    require(struct.unpack_from('<I', data, 4)[0] == edition, 'firmware identity')
    d = decode(data, board=board)
    n, gen = d['frames'], d['generation']
    gaps = ack_cycles(data, n, edition)
    ends = list(accumulate(gaps))
    require(n == int(last['frames']) and gen == int(last['gen']) and gen >= n > 1 and
            not d['failed'] and not d['truncated'] and len(ends) == n and min(gaps) > 0 and
            d['runtime']['result'] == 1 and struct.unpack_from('<I', data, 1568 + 1392)[0] == 6000,
            'incomplete ACK or timer ledger')
    counters = check_windows(ends, last, d['last_ack_ms'])
    tx = d['transfers']
    def total(k):
        return sum(b[k] for b in d['bins'])
    require(total('ingress_bytes') == sum(tx[k]['bytes'] for k in OPS[:4]) and
            total('d0_calls') == tx['D0']['calls'] and
            all(total(k.lower() + '_bytes') == tx[k]['bytes'] for k in OPS[4:8]), 'SPI accounting')
    return d, gaps, ends, counters, digests


def read(directory, edition, index):
    d, gaps, ends, counters, digests = read_ledger(directory, edition, index,
                                                  board=0xa4, crc=0xc50a8304)
    n, gen, tx = d['frames'], d['generation'], d['transfers']
    peaks = []
    previous = 0
    for p in sorted(d['peaks'], key=lambda v: v['frame']):
        frame = p['frame']
        offset = p['generation'] - frame
        require(previous <= offset <= gen - n, 'nonmonotone generation ledger')
        previous = offset
        t = ends[frame - 1] / HZ
        if edition >= 1418 or 10 <= t < 25 or 45 <= t < 50 or p['gap_ms'] >= {1412: 150, 1414: 90, 1415: 70, 1416: 70, 1417: 70, 1418: 70, 1419: 70}[edition]:
            probe = p.get('input_probe', {})
            peaks.append(dict(ack_s=round(t, 6), frame=frame, generation=p['generation'],
                              generation_minus_serial=offset, gap_ms=p['gap_ms'],
                              first_d1_ms=p['first_d1_relative_ms'],
                              ready_to_d1_ms=probe.get('ready_response_to_d1_ms'),
                              d0_bracket_ms=probe.get('ready_uncertainty_ms'), data_ms=p['data_ms'],
                              last_d2_to_commit_ms=p['end_d2_to_commit_ms'],
                              commit_to_seal_ms=p['commit_to_seal_ms'],
                              seal_to_wire_ms=p['seal_entry_to_wire_done_ms'],
                              wire_to_ack_ms=p['wire_done_to_ack_ms']))
            if 'tile_probe' in p:
                peaks[-1].update(slot=p['slot'], **p['tile_probe'])
    extra = {}
    if edition in (1420, 1421, 1422, 1423):
        count = {1422: 9, 1423: 7}.get(edition, 10)
        samples = {p['slot']: p for p in peaks if p['slot'] < count}
        require(d['late_samples'] == len(samples) == count, 'incomplete 49 s diagnostics')
        extra['transition_ten'] = transition_ledger(gaps, samples)
        cuts = [p for p in peaks if p['slot'] >= count]
        extra['late_peaks' if edition == 1420 else 'cut_peaks'] = cuts
        if edition >= 1421:
            require(sorted(p['slot'] for p in cuts) == list(range(count, 12)), 'missing cut probes')
            if edition in (1422, 1423):
                # First two cuts are consecutive early display receipts.
                # The remaining slots are peaks in separate windows.
                require(d['early_samples'] == 2 and [p['slot'] for p in cuts] == list(range(count, 12))
                        and cuts[1]['frame'] == cuts[0]['frame'] + 1,
                        'nonconsecutive early receipts')
            # Only the first seven to ten receipts have stage probes. Follow the ACK ledger
            # beyond them to catch a stall shifted to a later frame.
            start = samples[0]['frame'] - 1
            require(start + 20 <= len(gaps), 'missing transition follow-up')
            extra['transition_followup'] = dict(
                gap_11_ms=round(gaps[start+10] * 1000 / HZ, 4),
                total_20_ms=round(sum(gaps[start:start+20]) * 1000 / HZ, 4))
    if edition >= 1415:
        extra['focus'] = focus(gaps, ends, edition)
        extra['five_second_acks'] = [bisect_left(ends, (s + 5) * HZ) - bisect_left(ends, s * HZ)
                                     for s in range(0, 60, 5)]
        require(sum(extra['five_second_acks']) == n, 'incomplete five second partition')
    if edition >= 1423:
        # Preserve exact start-bin totals separately from completed displays.
        # A borrowed frame can start in a different bin from its final ACK.
        scroll, = (row for row in d['bins'] if row['start_s'] == 40)
        extra['scroll_40_45'] = dict(scroll, acks=extra['five_second_acks'][8])
    if edition >= 1416:
        # Attribute intervals to their ending ACK. Keep the same 1415
        # aggregate bins and separately expose the post-transition bursts.
        extra['four_period_bursts'] = {}
        for a,b in [(10,12),(38,39),(49,50),(55,60)]:
            samples = [(round(g * 60 / HZ), t) for g, t in zip(gaps, ends)
                       if HZ * a <= t < HZ * b]
            streak = best = 0
            for periods, _ in samples:
                streak = streak + 1 if periods == 4 else 0
                best = max(streak, best)
            extra['four_period_bursts'][f'{a}-{b}'] = dict(
                consecutive=best, approx_periods=dict(sorted(Counter(v for v, _ in samples).items())),
                ack_s=[round(t / HZ, 6) for v, t in samples if v == 4])
        extra['transition_peaks'] = [
            dict(frame=p['frame'], ack_s=round(ends[p['frame']-1] / HZ, 6),
                 gap_ms=p['gap_ms'], first_d1_ms=p['first_d1_relative_ms'],
                 to_commit_ms=p['to_commit_ms'], commit_to_seal_ms=p['commit_to_seal_ms'],
                 seal_to_wire_ms=p['seal_entry_to_wire_done_ms'], wire_to_ack_ms=p['wire_done_to_ack_ms'])
            for p in d['peaks'] if p['frame'] > 1 and p['gap_ms'] >= 60]
    if edition >= 1417:
        # Keep all ACKs near the transitions, including those outside the
        # firmware's bounded set of peak diagnostics. Serials are one-based.
        extra['ack_detail'] = [
            dict(frame=i, ack_s=round(t / HZ, 6), gap_ms=round(g * 1000 / HZ, 4))
            for i, (g, t) in enumerate(zip(gaps, ends), 1)
            if i <= 24 or 10.5 * HZ <= t < 11.2 * HZ or 49 * HZ <= t < 50.1 * HZ
            or (edition >= 1421 and (11.2 * HZ <= t < 11.5 * HZ or 38 * HZ <= t < 39 * HZ
                                     or 50.1 * HZ <= t < 51 * HZ))
            or (edition >= 1419 and 57 * HZ <= t < 59 * HZ)
            or (edition >= 1423 and 53.9 * HZ <= t < 54.2 * HZ)]
    if edition in (1414, 1415, 1416, 1417, 1418, 1419, 1420, 1421, 1422, 1423):
        extra['tick_windows'] = counters
        extra['over_ms'] = {str(ms): sum(x * 1000 > HZ * ms for x in gaps[1:])
                            for ms in (70, 75, 90)}
        extra['plan_generation_at_stop'] = d['runtime']['plan_generation']
    return dict(index=index, **extra, sha256=digests, frames=n, generation=gen, partial=bool(d['partial']),
                last_ack_s=round(ends[-1] / HZ, 6), cadence=summary(d), peaks=peaks,
                tail={k: d['runtime'][k] for k in ('receiver_error', 'video_error', 'window_error',
                                                     'sink_error', 'plan_error', 'sent', 'retired')},
                spi_ms_per_display={k: round(tx[k]['total_ms'] / n, 4) for k in OPS},
                spi_calls={k: tx[k]['calls'] for k in OPS},
                windows={f'{a}-{b}': window(d, gaps, ends, a, b) for a, b in WINDOWS})


def collect(directory, edition, indices):
    runs = [read(directory, edition, i) for i in indices]
    require(len({r['sha256']['frame'] for r in runs}) == len(runs), 'duplicate frame log')
    means = {}
    for key in runs[0]['windows']:
        rows = [r['windows'][key] for r in runs]
        means[key] = {k: round(mean(row[k] for row in rows), 5) for k in ('fps', 'over70', 'max_gap_ms')}
    result = dict(edition=edition, game='Contra (U) [!]', crc='c50a8304', seconds=60,
                  notes=[
                      'No input per player. Intervals omit startup and use ACK endpoints, not VBlank counters.',
                      'Frame-start bins use 10 ms phase counters, can include a partial tail and differ from ACK counts.',
                      'SPI timings overlap phases. Wire estimates hold D1+D2+D3+E1+E9 bytes fixed at 2625 or 5250 kHz.',
                      'Wire savings are not elapsed time savings. Polls, EA and driver overhead are excluded.',
                      'Generation offsets are cumulative. A4 input brackets cannot establish individual discard reasons.'],
                  mean_per_run=means, runs=runs)
    for version, filename in ((1412, 'nes-cost1414.json'), (1414, 'nes-hardware1414.json'), (1415, 'nes-hardware1415.json'), (1416, 'nes-hardware1416.json'), (1417, 'nes-hardware1417.json'), (1418, 'nes-hardware1418.json'), (1419, 'nes-hardware1419.json'), (1420, 'nes-hardware1420.json'), (1421, 'nes-hardware1421.json'), (1422, 'nes-hardware1422.json')):
        if edition <= version:
            continue
        base = json.loads((ANALYSIS / filename).read_bytes())
        require(base['edition'] == version and base['crc'] == result['crc'], 'baseline identity')
        result[f'change_from_{version}'] = {
            k: {field: round(v - base['mean_per_run'][k][field], 5) for field, v in row.items()}
            for k, row in means.items()}
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, default=Path.home() / 'Downloads')
    parser.add_argument('--edition', type=int, choices=(1412, 1414, 1415, 1416, 1417, 1418, 1419, 1420, 1421, 1422, 1423), default=1412)
    parser.add_argument('--indices', type=int, nargs='+', help='0 means no filename suffix')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    indices = args.indices or ([4, 5] if args.edition == 1412 else [0])
    report = json.dumps(collect(args.directory, args.edition, indices), indent=2)
    if args.output:
        require((args.edition == 1412 or args.output.resolve() != ANALYSIS / 'nes-cost1414.json')
                and (args.edition == 1422 or args.output.resolve() != ANALYSIS / 'nes-hardware1422.json')
                and (args.edition == 1423 or args.output.resolve() != ANALYSIS / 'nes-hardware1423.json')
                and (args.edition == 1421 or args.output.resolve() != ANALYSIS / 'nes-hardware1421.json')
                and (args.edition == 1420 or args.output.resolve() != ANALYSIS / 'nes-hardware1420.json')
                and (args.edition == 1419 or args.output.resolve() != ANALYSIS / 'nes-hardware1419.json')
                and (args.edition == 1418 or args.output.resolve() != ANALYSIS / 'nes-hardware1418.json')
                and (args.edition == 1417 or args.output.resolve() != ANALYSIS / 'nes-hardware1417.json')
                and (args.edition == 1416 or args.output.resolve() != ANALYSIS / 'nes-hardware1416.json')
                and (args.edition == 1415 or args.output.resolve() != ANALYSIS / 'nes-hardware1415.json')
                and (args.edition == 1414 or args.output.resolve() != ANALYSIS / 'nes-hardware1414.json'),
                'keep the reference measurements')
        args.output.write_bytes((report + '\n').encode())
    else:
        print(report)
