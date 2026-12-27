# SPDX-License-Identifier: MIT
"""Star Soldier CS1 baseline. The Mesen object model predicts demand, not FPS.

python tools/star_cart1424.py --capture
python tools/star_cart1424.py --edition 1424 --indices 0 1 2
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import mean
import struct
from unittest.mock import patch
from zlib import crc32

from metrics_fps1414 import HZ, read_ledger, window, require
from play_cart1424 import OUT

CRC = 0x54690480
WORK = OUT / 'star'
WINDOWS = ((0, 15), (15, 20), (20, 55), (55, 60))
# NTSC, about 60 s. Record the last PPU mode and primary OAM for each frame.
LUA = """local out=assert(io.open(@OUT@,"wb"))
local f,ctrl,mask=0,0,0
emu.addMemoryCallback(function(a,v)
 if a&7==0 then ctrl=v elseif a&7==1 then mask=v end
end,emu.callbackType.write,0x2000,0x3fff)
emu.addEventCallback(function() emu.setInput({},0) end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 f=f+1
 out:write(string.pack('<I2BB',f,ctrl,mask))
 for i=0,255 do out:write(string.char(emu.read(i,emu.memType.nesSpriteRam))) end
 if f==3607 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""


def capture(folder):
    import probe_surom1085 as ref
    rom = folder / 'frame/Star Soldier (Japan).nes'
    require(crc32(rom.read_bytes()) == CRC, 'Star Soldier Japan ROM')
    lua = WORK / 'tests/nes-functional/owners.lua'
    lua.parent.mkdir(parents=True, exist_ok=True)
    lua.write_text(LUA)
    with patch.object(ref, 'ROOT', WORK):
        data = ref.run_script('star', rom, 'owners', WORK, disable_db=True)
    require(len(data) == 3607 * 260, 'partial OAM log')
    (WORK / 'owners.bin').write_bytes(data)


def objects(oam):
    # 8x8 only. Assume no mid-frame changes in OAM, CHR bank or sprite size.
    # Count old rank fragments plus the original-index fragments. Ignore
    # transparent pixels, but retain fully transparent rows as the taps do.
    rows = defaultdict(list)
    for owner, (top, tile, attr, x) in enumerate(struct.iter_unpack('4B', oam)):
        for y in range(max(8, top+1), min(232, top+9)):
            if len(rows[y]) < 8:
                rows[y].append((owner, (top, tile, attr & 0xe3, x)))
    last, primary = {}, set()
    count = 0
    for y in sorted(rows):
        for rank, (owner, tag) in enumerate(rows[y]):
            if last.get(rank) != tag:
                last[rank] = tag
                count += 1
            primary.add(owner)
    return count, len(primary)


def model():
    data = (WORK / 'owners.bin').read_bytes()
    require(len(data) == 3607 * 260, 'partial OAM log')
    demand = []
    for i, (frame, ctrl, mask, oam) in enumerate(struct.iter_unpack('<HBB256s', data)):
        require(frame == i + 1 and not (ctrl & 32), 'expected 8x8 sprites')
        if mask & 24 == 24:
            demand.append((i / 60.0988, *objects(oam)))
    result = {}
    for a, b in WINDOWS:
        pairs = [(rank, primary) for sec, rank, primary in demand if a <= sec < b]
        result[f'{a}-{b}'] = dict(enabled=len(pairs), **{
            name: dict(mean=round(mean(x), 3), peak=max(x), over128=sum(n > 128 for n in x))
            for name, x in zip(('rank', 'primary'), zip(*pairs))})
    return result


def host_check():
    from check_fps1414 import SIZES, probe
    from spi_fps1414 import PARTS
    from hashlib import sha256
    base = OUT / 'bubble/primary'
    spi = json.loads((base / 'spi1414/result.json').read_bytes())
    require(spi['board'] == 'cs1' and len(spi['phases']) == 16, 'run cs1-spi')
    for part in PARTS:
        name = part + '.sv'
        require(sha256((base/'cs1'/name).read_bytes()).hexdigest() == spi['sources'][name],
                'CS1 RTL changed')
    for mode in ('debug', 'release'):
        elf = OUT / 'arm06' / mode / 'link/src/obj-nes-100/sd2snes.elf'
        for board in (0x81, 0xae):
            for op, size in SIZES.items():
                require(probe(elf, op, size, board)[-1] == 2_625_000, 'unexpected SPI rate')
    return dict(linked_cs1_hz=2625000, rtl=spi)


def measure(folder, edition, index):
    d, gaps, ends, ticks, hashes = read_ledger(folder, edition, index, board=0x81, crc=CRC)
    windows = {}
    for a, b in ((0, 60), *WINDOWS):
        w = window(d, gaps, ends, a, b)
        w['per_start'] = {k: v for k, v in w['per_start'].items() if not k.startswith('wire_')}
        windows[f'{a}-{b}'] = w
    # The gameplay interval cuts across 5 s bins. Use individual ACKs only.
    active = [gaps[i] for i, t in enumerate(ends) if 16 * HZ <= t < 54 * HZ]
    require(active, 'empty gameplay interval')
    windows['16-54'] = dict(acks=len(active), fps=round(len(active) / 38, 5),
                            max_gap_ms=round(max(active) * 1000 / HZ, 4),
                            over70=sum(x > HZ * .070 for x in active))
    return dict(edition=edition, index=index, sha256=hashes, ticks=ticks,
                windows=windows, e8=d['transfers']['E8'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--folder', type=Path, default=Path.home() / 'Downloads')
    parser.add_argument('--edition', type=int, choices=(1423, 1424, 1425, 1426, 1427, 1428, 1429, 1430), default=1423)
    parser.add_argument('--indices', type=int, nargs='+', default=[4])
    parser.add_argument('--capture', action='store_true')
    args = parser.parse_args()
    content = dict(runs=[measure(args.folder, args.edition, i) for i in args.indices])
    require(len({run['sha256']['frame'] for run in content['runs']}) == len(args.indices),
            'duplicate frame log')
    if args.capture:
        capture(args.folder)
        content['mesen_oam_model'] = model()
        content['cs1_spi'] = host_check()
    print(json.dumps(content, indent=2))
