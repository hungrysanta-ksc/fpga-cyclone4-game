# SPDX-License-Identifier: MIT
"""Replay 1413's saved PPU pins on their original collectors under the FLOAT wrapper."""
from hashlib import sha256
import argparse
import json
import loader_cart1102 as spi
from prepare_boards1311 import PROBES

SOURCE = PROBES/'nes-window1413'
OUT = PROBES/'nes-window1433'
SCENES = {'ten5503': ('sim2', 'cool'), 'dqk': ('sim2', 'm5f'),
          'ast4552': ('sim2', 'ms'), 'ten2400': ('sim1', 'cool')}
FILES = ('nes_native_planes165 nes_native_compact181 nes_native_raster181 '
         'nes_patch_rows181 nes_patch_capture181 nes_native_frame201')


def group_audit(pins):
    # Bit offsets follow pins1106.svh. For the two captured COOL images all
    # 224 rows have exactly 33 BG high-plane reads, with no raw replacements.
    rows = [[] for _ in range(224)]
    for line in pins.read_bytes().splitlines():
        v = int(line.split()[1], 16)
        if not (v >> 297) & 1:
            continue
        dot = (v >> 308) & 511
        row = ((v >> 317) & 511) + (dot >= 321) - 8
        col = int(dot >= 329) if dot >= 321 else ((dot+7) >> 3)+1
        if 0 <= row < 224 and col <= 32:
            assert col == len(rows[row])
            rows[row].append(((v >> 237) & 7, (v >> 241) & 16383, (v >> 291) & 3))
    assert all(len(row) == 33 for row in rows)
    starts = [i for i, row in enumerate(rows)
              if not i or not row[0][0] or row[0][0] != rows[i-1][0][0]+1
              or [x[1:] for x in row] != [x[1:] for x in rows[i-1]]]
    return dict(groups=len(starts), starts=starts, unaligned=[i for i in starts if i % 8])


def run(key, trial, name, dest, cool, prior_5503=None):
    folder = SOURCE/trial
    board = folder/name
    pins = folder/(key+'-pins.txt')
    assert 'PASS SAVE STOP cold LOAD 64 fetches 61440 pixels' in (
        folder/(key+'-vsim.log')).read_text(errors='replace')
    tb = (spi.TESTS/'replay1106.sv').read_text().replace('@PINS@', 'pins.txt').replace('@CLIP@', '0')
    tb = tb.replace(' dut(', " dut(.snapshot_conflict(1'b0),")
    if cool:
        # The older save test recorded the unplugged ROM service valid bit.
        # Its 19005 CHR reads are on external SRAM. Use the actual retail
        # collector connection after initialization, preserving every pin.
        assert name == 'cool'
        joint = (board/'nes_live_joint.sv').read_text()
        assert "assign rom_ppu_valid=memory_ready && ppumem_addr[21:18]==4'h8;" in joint
        assert '.ppu_read(ppumem_read),.ppu_valid(rom_ppu_valid)' in joint
        data = [int(line.split()[1], 16) for line in pins.read_bytes().splitlines()]
        reads = [v for v in data if (v >> 274) & 1 and ((v >> 255) & 15) == 8]
        assert len(reads) == 19005 and not any((v >> 273) & 1 for v in reads)
        assert tb.count('.ppu_valid(ppu_valid)') == 1
        tb = tb.replace('.ppu_valid(ppu_valid)', ".ppu_valid(physical_address[21:18]==4'h8)")
    if name == 'ms':
        tb = tb.replace(' nes_native_frame201', ' logic change; logic [7:0] pattern;\n nes_native_frame201')
        tb = tb.replace(' dut(', ' dut(.address_change(change),.pattern_data(pattern),')
        tb = tb.replace('{scanline,dot,color,', '{change,pattern,scanline,dot,color,')
    if prior_5503 and key == 'ten5503':
        log = (OUT/('scenes-pins'+prior_5503)/'replay-1433-ten5503-vsim.log').read_text(errors='replace')
        assert '# Errors: 0,' in log and '# PASS replay' in log
    else:
        log = spi.run('replay-1433-'+key, board, 'replay1106', tb, FILES, OUT=dest, pins=pins)
    status, = [line for line in log.splitlines() if line.startswith('# CAPTURE ')]
    print(key, status, flush=True)
    audit = group_audit(pins) if cool else None
    if cool and key == 'ten5503':
        assert 'valid=0 errors=0000800 patcherr=00' in status and not log.count('# WORD ')
        assert audit['groups'] == 33 and audit['unaligned'] == [137, 153, 169, 185, 201]
    elif cool:
        assert 'valid=1 errors=0000000 patcherr=00' in status and audit['groups'] == 28
    return dict(folder=trial, board=name, retail_valid=cool, pins_sha256=sha256(pins.read_bytes()).hexdigest(),
                status=status, words=log.count('# WORD '), groups_from_pins=audit,
                reused_log=prior_5503 if key == 'ten5503' else None)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('label')
    parser.add_argument('--cool', action='store_true', help='Replay only COOL, with retail CHR validity')
    parser.add_argument('--prior-5503', help='Retain an earlier COOL capture overflow as a negative case')
    args = parser.parse_args()
    label = args.label
    assert label.isdecimal()
    assert not args.prior_5503 or (args.cool and args.prior_5503.isdecimal())
    dest = OUT/('scenes-pins'+label)
    dest.mkdir()
    rows = {key: run(key, *source, dest, args.cool, args.prior_5503) for key, source in SCENES.items()
            if not args.cool or source[1] == 'cool'}
    (dest/'index.json').write_text(json.dumps(rows, indent=2)+'\n')
