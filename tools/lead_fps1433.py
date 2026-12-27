# SPDX-License-Identifier: MIT
"""Replay out-of-order ordinary map DATA on the packed M5U 65816 client."""
from hashlib import sha256
import json
from struct import pack, unpack_from
import sys
from unittest.mock import patch

import column_fps1432 as column

OUT = column.PROBES / 'nes-window1433'
ORIGINAL = column.fixture
# Leave four rows untouched per page. The two cold banks contain all 64 rows.
RUNS = ((0, 8), (12, 32), (32, 40), (44, 64))
ROWS = [i for start, end in RUNS for i in range(start, end)]
CASES = {'dense': (0, 0, False)}
for side, first in (('left', 12), ('right', 44)):
    for n in (3, 6):
        CASES[side + str(n)] = first, n, False
        CASES[side + str(n) + '_before_tile'] = first, n, True


def fixture(case):
    first, n, before_tile = CASES[case]
    source, original_maps = ORIGINAL('dense')
    packets, history = [], []
    page = bytearray(original_maps[0])
    for g in range(1, 8):
        frame = [(p, b) for p, b in source if unpack_from('<H', p, 8)[0] == g]
        if g <= 2:
            assert original_maps[g-1] == page
            packets.extend(frame)
            history.append(bytes(page))
            continue
        # Each changed cell differs from both the previous and stale bank.
        # Use only tile IDs 1..3 provided by the original op7 fixture.
        for row in ROWS:
            for x in range(32):
                i = row * 64 + x * 2
                page[i] = 1 + (page[i] + ((x // 7 + row // 11) & 1)) % 3
                assert page[i] not in (history[-1][i], history[-2][i])
        lead, rest = [], []
        for start, end in RUNS:
            for row in range(start, end, 3):
                data = page[64*row:64*min(row+3, end)]
                header = pack('<BBHIHHHH', 2, 2, 0, g, g, 64*row, len(data), 0)
                group = lead if first <= row < first + n else rest
                group.append((header + data, b''))
        assert len(lead) == n // 3
        begin, tile, *trailer = [(p, b) for p, b in frame if p[1] != 2]
        assert begin[0][0] == 1 and tile[0][0] == 7 and trailer[-1][0][0] == 3
        front = [*lead, tile] if before_tile else [tile, *lead]
        rebuilt, written = bytearray(history[-2]), []
        for seq, (p, bulk) in enumerate([begin, *front, *rest, *trailer]):
            packets.append((p[:2] + pack('<H', seq) + p[4:], bulk))
            if p[1] == 2:
                at, length = unpack_from('<HH', p, 10)
                assert p[0] == 2 and length == len(p)-16 <= 192
                assert at % 64 == length % 64 == 0
                rebuilt[at:at+length] = p[16:]
                written.extend(range(at//64, (at+length)//64))
        assert sorted(written) == ROWS and written[:n] == list(range(first, first+n))
        assert written[n:] == [i for i in ROWS if not first <= i < first+n]
        assert rebuilt == page
        history.append(bytes(page))
    return packets, history


def receipts(events, packets):
    acks = [bytes.fromhex(data) for _, event, data in events if event == 'ack']
    display, order = [], []
    for (p, _), ack in zip(packets, acks, strict=True):
        assert ack == bytes((int(p[0] == 3), p[0])) + p[2:10] + b'\x65\x9a'
        g, at, length = unpack_from('<HHH', p, 8)
        if p[0] == 3:
            display.append(ack.hex())
        if g == 3 and p[1] == 2:
            order.append([at // 64, length // 64])
    return dict(display_receipts=display, first_warm_map_packets=order)


def main(name):
    assert name.startswith('lead-test') and name[9:].isdigit()
    dest = OUT / name
    dest.mkdir(parents=True)
    program = bytes.fromhex(column.PROGRAM.read_text())
    boot = bytes.fromhex((column.CLIENT / 'sink-program.hex').read_text())
    assert len(program) == 7168 and program[:5120] == boot[:5120]
    cart = bytearray((column.CLIENT / 'sink165.sfc').read_bytes())
    cart[:len(program)] = program
    rom = dest / 'client.sfc'
    rom.write_bytes(cart)
    with patch.multiple(column, fixture=fixture, SUCCESS=tuple(CASES), service=receipts):
        results = {key: column.run(dest, key, rom) for key in CASES}
    control = results['dense']
    for case, row in results.items():
        assert row['display_acks'] == 7 and row['packets'] == control['packets']
        assert row['service']['display_receipts'] == control['service']['display_receipts']
        assert row['image_sha256'] == control['image_sha256']
        for g in range(1, 8):
            for suffix in (('wram', 'vram', 'peer') if g > 1 else ('wram', 'vram')):
                file = f'{g}.{suffix}'
                assert (dest/case/file).read_bytes() == (dest/'dense'/file).read_bytes()
    report = dict(program_sha256=sha256(program).hexdigest(), cases=results,
                  cold_frames=2, warm_frames=5, warm_rows_per_frame=len(ROWS),
                  scope='M5U 65816 in Mesen, synthetic packets with one MMIO head. No ARM or SPI timing.')
    (dest / 'result.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main(sys.argv[1])
