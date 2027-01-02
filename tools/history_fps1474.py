# SPDX-License-Identifier: MIT
"""V47 reject/recovery history. Run check() under the licensed wrapper only.

python tools/history_fps1474.py <nes-stop-debug1474.bin> [...]
Counts refer to transitions in the final RUN, not the number of lost frames.
"""
from pathlib import Path
import json
import re
import sys

# Cortex-M4 nes_run136_report. history157() in nes_run136.inc already rotates
# the ring at the next-write slot and stores the two SPI halves in wire order.
SIZE, HISTORY, VALID = 328, 129, 321


def unpack(raw):
    word = int.from_bytes(raw, 'big')
    kind = word >> 94
    if len(raw) != 12 or kind not in (1, 2) or (word >> 59) & 3 != 2:
        raise ValueError('not a V47 1474 rejection history entry')
    errors = word >> 61
    return dict(event='reject' if kind == 1 else 'recover',
                generation=((word >> 51 & 255) << 8) | (word >> 86 & 255),
                rom=errors >> 24 & 1, raster=errors >> 16 & 255,
                compact=errors >> 8 & 255, fetch=errors & 255,
                patch=word >> 43 & 255, mask=word >> 35 & 255,
                rows=word >> 27 & 255, groups=word >> 21 & 63,
                objects=word >> 13 & 255, exceptions=word >> 5 & 255,
                palettes_capped=word & 31)


def decode(data):
    if len(data) != SIZE:
        raise ValueError(f'expected {SIZE} bytes of nes_run136_report')
    valid, flags, count = data[VALID:VALID + 3]
    if not valid:
        return dict(available=False)
    if valid != 1 or flags > 3 or count > 16 or (count and not flags & 1):
        raise ValueError('invalid STOP history metadata')
    entries = [unpack(data[p:p+12]) for p in range(HISTORY, HISTORY+count*12, 12)]
    return dict(available=True, stopped=bool(flags & 1), fault=bool(flags & 2),
                full=count == 16, entries=entries)


def verify(log):
    # Model the exact history157() copy from the physical SPI response bytes.
    pages = [(int(cmd, 16), bytes.fromhex(rx)) for cmd, rx in
             re.findall(r'SPI1474 ([0-9a-fA-F]{2}) ([0-9a-fA-F]{14})', log)]
    reports = []
    for j, (cmd, response) in enumerate(pages):
        if cmd != 0x77 or not response[2] or pages[j+1][0] < 0xa0:
            continue
        _, flags, count, head, *_ = response
        report = bytearray(SIZE)
        first = head if count == 16 else 0
        for k in range(count * 2):
            op, reply = pages[j + 1 + k]
            assert op == 0xa0 + ((2*first+k) & 31) and reply[0] == 0xe5
            report[HISTORY + 6*k:HISTORY + 6*k + 6] = reply[1:]
        report[VALID:VALID+3] = bytes((1, flags, count))
        reports.append(decode(report))
    assert len(reports) == 2
    for result, ids in zip(reports, (range(2, 18), [20])):
        assert result['full'] != result['fault'] and result['stopped']
        assert len(result['entries']) == len(ids)
        for e, i in zip(result['entries'], ids):
            ok = i % 2
            assert e == dict(event='recover' if ok else 'reject', generation=0x12f8+2*i,
                             rom=1-ok, raster=0 if ok else 2, compact=0 if ok else 4,
                             fetch=0 if ok else i, patch=0 if ok else 128+i, mask=0x9e,
                             rows=224, groups=20+i, objects=121+i, exceptions=i,
                             palettes_capped=min(24+i, 31)), e
    return reports


def check(source='hold'):
    from board_fps1474 import OUT
    from loader_cart1102 import run
    work = OUT/('history' if source=='hold' else 'history-reference')
    work.mkdir(exist_ok=True, parents=True)
    modules = 'nes_reject_witness180 nes_ppu_history157 nes_run_observer134'
    log = run('history1474', OUT/source/'v47', 'history1474',
              Path(__file__).with_suffix('.sv').read_text(), modules, OUT=work)
    reports = verify(log)
    (work/'decoded.json').write_text(json.dumps(reports, indent=2)+'\n')
    print('PASS history1474 SPI, STOP offsets, wrap, rerun, freeze')
    return reports


if __name__ == '__main__':
    for path in sys.argv[1:]:
        print(json.dumps({path: decode(Path(path).read_bytes())}, indent=2))
