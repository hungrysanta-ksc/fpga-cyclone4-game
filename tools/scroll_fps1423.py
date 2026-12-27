# SPDX-License-Identifier: MIT
"""Alternating-bank ARM replay of the sprite-free part of the 40–45 s window.

Run with "collect" once, then pass an ARM build root, mode and --parity 0 or 1.
Each pass samples every second display from a private no-input Mesen run.
These phases are controls, not a reconstruction of hardware ACK timing.
"""
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from struct import iter_unpack
from unittest.mock import patch
import argparse
import json

from PIL import Image
import capture_fps1422 as cut
import visible_fps1422 as visible
from check_nes_hybrid1275 import V
from prepare_fps1422 import ARM, OUT as BASE
from stream_fps1417 import Trial, layout as arm_layout

OUT = BASE.parent / 'nes-window1423/scroll-inputs'
START, STOP = 2404, 2583


def collect():
    """Keep the Mesen NMI state, screenshot and trailing fine X byte private."""
    assert not (OUT / 'demo.trace').exists(), 'existing snapshots'
    src = cut.src
    origin = src.ref.run_script

    def limited(*args, **kwargs):
        path = OUT / 'tests/nes-functional/demo.lua'
        code = path.read_text()
        a, b = code.index('if ((frame>=635'), code.index(' and frame~=last then')
        code = code[:a] + 'if frame>=2360 and frame<=2710' + code[b:]
        path.write_text(code.replace("out:write(png,'END_NMI_1417')",
                                     "out:write(png,string.char(s['ppu.xScroll']),'END_NMI_1417')"))
        kwargs['BLANK_NMI'] = 'true'
        return origin(*args, **kwargs)

    with patch.object(src, 'CAP', OUT), patch.object(src.ref, 'run_script', limited):
        src.collect()
    assert all((OUT / f'u{n}.trace').is_file() for n in range(2360, 2711))
    for n in range(2360, 2421):
        name = f'u{n}.trace'
        assert (OUT / name).read_bytes()[:-1] == (cut.OUT / name).read_bytes()


@lru_cache(None)
def source(k):
    """NMI k+1 follows display k. The scroll stops and sprites enter at 2583."""
    n = k + 1
    name = f'u{n}'
    raw = (OUT / (name + '.trace')).read_bytes()
    with patch.object(cut.src, 'CAP', OUT):
        mem = cut.src.state(name)
    meta = list(map(int, raw.split(b'\n', 1)[0].split()))
    ctrl, mask, v, t = (meta[i] for i in (7, 8, 15, 16))
    assert (meta[0], ctrl, mask) == (n, 177, 30)
    fine = raw[-1]
    assert 0 <= fine < 8 and t == 1025 + (k - 2335) // 8 and fine == (k - 2335) % 8
    # At the two rightmost NES columns the two-tile PPU prefetch
    # wraps to the other nametable, without changing the vertical row.
    x = 32 + (t & 31)
    fetch = (x + 2) % 64
    low = (fetch & 31) | ((fetch >> 5) << 10)
    assert v == 2048 + low and all(y >= 232 for y in mem[520:776:4])
    pattern = bytes(mem[784:8976])
    assert pattern == cut.ram(2333)[784:8976]
    palette = [mem[64 + 8 * (i % 4) + i // 4] for i in range(32)]
    nt = mem[8976:11024]
    bg = []
    for row in range(1, 29):
        for col in range(x, x + 33):
            base, c = col // 32 % 2 * 1024, col % 32
            attr = nt[base + 960 + row // 4 * 8 + c // 4] >> ((row & 2) * 2 + (c & 2)) & 3
            bg.append(256 + nt[base + row * 32 + c] + (attr << 14))
    raster = [(0x1ec << 32) | (fine << 30) | (t << 15) | ((y % 8) << 12) |
              ((y // 8 + 1) << 5) | low for y in range(224)]
    frame = [bg, list(range(224)), [], [], raster, palette, [], []]
    if k <= 2370:
        assert frame == cut.frame(k)
    img = Image.open(BytesIO(raw[raw.index(b'\x89PNG'):-1])).convert('RGB')
    return frame, pattern, img.crop((0, 8, 256, 232)).tobytes()


def seq(parity=0):
    """Extend the 1422 two-bank setup with a fixed two-frame sampling interval."""
    assert parity in (0, 1)
    packets = cut.mid(2332 + parity)
    for k in range(2338 + parity, STOP, 2):
        frame = cut.frame(k) if k < 2359 else source(k)[0]
        cut.append(packets, frame, True)
    return packets


def placement(scroll):
    """Read the HDMA destinations, including any aligned coarse-X rebasing."""
    lines = []
    assert scroll[-1] == 0
    for count, x, y in iter_unpack('<BHH', scroll[:-1]):
        lines.extend([(x, y)] * count)
    assert len(lines) == 224 and all(x == lines[0][0] for x, _ in lines)
    return lines[0][0], tuple(((y + 1 + lines[y][1]) & 255) >> 3 for y in range(0, 224, 8))


def trace(root, mode, packets):
    """Read the actual map_dirty field counted by nes_budget210_display.

    Wire traffic additionally refreshes stale rows in the alternating bank.
    """
    trial = Trial(root, mode, arm_layout(root, mode))
    trial.restart(packets)
    trial.uc.mem_write(trial.symbols['nes_board_id'], b'\xa4')
    trial.peer.delay = 2
    video = trial.layout['nes_native_video165']
    for g in range(1, len(packets) + 1):
        start = len(trial.trace)
        assert trial.play_frame(g) and trial.peer.sent == trial.peer.retired
        dirty = int.from_bytes(trial.uc.mem_read(V + video['map_dirty'], 8), 'little')
        yield trial.trace[start:], dirty, trial.uc.mem_read(V + video['map'], 4096)


def check(root=ARM, mode='debug', parity=0):
    packets = seq(parity)
    first = 2332 + parity
    keys = [None] * 5 + list(range(first, STOP, 2))
    banks = [({}, bytearray(4096)) for _ in range(2)]
    oam, cgram = bytearray([255]) * 544, bytearray([255]) * 512
    lut, rgb = visible.palette(), visible.mesen_palette()
    layout = [None, None]
    rows = []
    previous_dirty = None
    # The history and the entire sprite-free span have identical CHR.
    # cut.mid() checks the old history. Check the short extension here too.
    pattern = cut.ram(2333)[784:8976]
    for i, (k, (tx, dirty, page)) in enumerate(zip(keys, trace(root, mode, packets), strict=True)):
        b = i % 2
        if k is not None and k < 2359:
            assert cut.ram(k + 1)[784:8976] == pattern
        scroll = visible.apply(tx, banks[b], oam, cgram,
                               cut.ram(2319)[784:8976] if k is None else pattern)
        if k is None or k < START - 4:
            continue
        frame, _, image = source(k)
        palette = frame[5]
        assert banks[b][1] == page, k
        assert not any(oam[512:]) and all(y == 240 for y in oam[1:512:4]), k
        for j, idx in enumerate(palette[:16]):
            assert cgram[2*j:2*j+2] == lut[2*idx:2*idx+2], (k, j, idx)
        hofs, current = placement(scroll)
        prior = layout[b]
        layout[b] = current
        stale, previous_dirty = previous_dirty, dirty
        if k < START:
            continue
        assert cut.map_rows(tx) == (stale | dirty).bit_count(), k
        actual = visible.render(banks[b], scroll, [rgb[v] for v in palette])
        assert actual == image, (k, sum(a != b for a, b in zip(actual, image, strict=True)))
        fine = (frame[4][0] >> 30) & 7
        ring_x = ((frame[4][0] & 31) | ((frame[4][0] >> 5) & 32)) * 8 + fine
        assert hofs == ring_x or (not fine and not hofs), (k, hofs, ring_x)
        rows.append(dict(k=k, fine=fine, hofs=hofs, rebased=int(hofs != ring_x),
                         groups=len(set(current)),
                         moved=sum(a != b for a, b in zip(current, prior, strict=True)),
                         dirty=dirty.bit_count(), rows=cut.map_rows(tx),
                         map_wire=sum(len(q) for q in tx if q[0] == 225 and q[2] == 2),
                         e1=sum(len(q) for q in tx if q[0] == 225)))
    totals = {key: sum(row[key] for row in rows) for key in ('rebased', 'moved', 'dirty', 'rows', 'map_wire', 'e1')}
    per_fine = [sum(r['dirty'] for r in rows if r['fine'] == x) for x in range(8)]
    return dict(first=rows[0]['k'], last=rows[-1]['k'], step=2, frames=len(rows),
                pixels=len(rows)*256*224, mismatch=0, **totals, dirty_by_fine_x=per_fine, detail=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', nargs='?', default=str(ARM))
    parser.add_argument('mode', nargs='?', choices=('debug', 'release'), default='debug')
    parser.add_argument('--parity', type=int, choices=(0, 1), default=0)
    parser.add_argument('--detail', action='store_true')
    args = parser.parse_args()
    if args.root == 'collect':
        collect()
    else:
        report = check(Path(args.root), args.mode, args.parity)
        if not args.detail:
            del report['detail']
        print(json.dumps(report, indent=2))
