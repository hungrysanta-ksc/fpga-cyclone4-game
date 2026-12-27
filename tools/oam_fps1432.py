# SPDX-License-Identifier: MIT
"""Compare literal and repeated OAM packets on the packed M5U 65816 receiver."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from struct import pack_into, unpack_from
import subprocess
import sys

import column_fps1432 as column


OUT = column.PROBES / 'nes-window1432/oam'
PREFIXES = (None, 144, 160, 192)


def oam(g):
    prefix = b''.join(bytes(((i*7+g)%240, (i*11+g)%215, i%4, 32)) for i in range(36))
    tail = bytes((g, 240, 16+g, 32)) * 92
    high = bytes((i+g)%16 for i in range(32))
    return prefix + tail + high


def fixture(prefix):
    original, maps = column.fixture('dense')
    packets = []
    for p, tile in original:
        g, offset = unpack_from('<HH', p, 8)
        if p[1] != 4:
            packets.append((p, tile))
        elif not offset:
            expected = oam(g)
            if prefix is None:
                chunks = [(2, at, expected[at:at+192], 0) for at in (0, 192, 384)]
            else:
                pattern = expected[prefix:prefix+4]
                assert pattern*((512-prefix)//4) == expected[prefix:512]
                chunks = [(2, 0, expected[:prefix], 0), (8, prefix, pattern, 512-prefix),
                          (2, 512, expected[512:], 0)]
            for i, (op, at, data, expanded) in enumerate(chunks):
                head = bytearray(p[:16])
                head[0] = op
                pack_into('<H', head, 2, unpack_from('<H', p, 2)[0]+i)
                pack_into('<HHH', head, 10, at, len(data), expanded)
                packets.append((bytes(head)+data, b''))
    assert len(packets) == len(original)
    return packets, maps


def run(dest, prefix, rom):
    name = 'literal' if prefix is None else f'repeat{prefix}'
    out = dest/name
    out.mkdir()
    packets, maps = fixture(prefix)
    (out/'feed.txt').write_text(''.join(f'{p.hex()} {tile.hex()}\n' for p, tile in packets),
                                encoding='ascii', newline='\n')
    lua = out/'run.lua'
    script = column.script(out, name)
    anchor = "  dump(gen..'.vram',emu.memType.snesVideoRam,(bg&252)*512,4096)"
    assert script.count(anchor) == 1
    script = script.replace(anchor, anchor + "\n  dump(gen..'.oam',emu.memType.snesSpriteRam,0,544)")
    lua.write_text(script, encoding='utf8')
    with (out/'mesen.log').open('wb') as log:
        subprocess.run([column.MESEN, '--testRunner', lua, rom, '--timeout=15', '--doNotSaveSettings',
                        '--enableStdout', '--snes.disableFrameSkipping=true',
                        '--debug.scriptWindow.allowIoOsAccess=true', '--debug.scriptWindow.scriptTimeout=30'],
                       cwd=out, stdout=log, stderr=subprocess.STDOUT, timeout=80, check=True,
                       env=dict(os.environ, DOTNET_ROOT='C:/works/dotnet', DOTNET_ROOT_X64='C:/works/dotnet'),
                       creationflags=subprocess.CREATE_NO_WINDOW)
    events = [line.split(',') for line in (out/'events.csv').read_text().splitlines()]
    heads = [(int(t), int(x)) for t,e,x in events if e == 'head']
    acks = [(int(t), bytes.fromhex(x)) for t,e,x in events if e == 'ack']
    assert len(heads) == len(acks) == len(packets), (name, len(heads), len(acks), acks[-1])
    images, display_acks, service = [], [], []
    for g, page in enumerate(maps, 1):
        assert (out/f'{g}.oam').read_bytes() == oam(g), (name, g, 'PPU OAM')
        for suffix in ('wram', 'vram'):
            assert (out/f'{g}.{suffix}').read_bytes() == page, (name, g, suffix)
        rgb = (out/f'{g}.rgb').read_bytes()
        assert len(rgb) == 239*256*3 and len(set(rgb)) > 1
        images.append(sha256(rgb).hexdigest())
        rows = []
        for (p, _), (head, op), (ack, receipt) in zip(packets, heads, acks, strict=True):
            assert op == p[0] and receipt[:2] == bytes((int(op == 3), op))
            if unpack_from('<H', p, 8)[0] != g:
                continue
            if op == 3:
                display_acks.append(receipt.hex())
            if p[1] == 4:
                rows.append(dict(op=op, offset=unpack_from('<H', p, 10)[0], E1_B=len(p)+3,
                                 head=head, ack=ack, busy_ticks=ack-head))
        assert len(rows) == 3
        service.append(dict(g=g, packets=rows, busy_ticks=sum(r['busy_ticks'] for r in rows),
                            E1_B=sum(r['E1_B'] for r in rows), span_ticks=rows[-1]['ack']-rows[0]['head']))
    print('PASS', name, len(display_acks), [r['busy_ticks'] for r in service], flush=True)
    return name, dict(display_acks=display_acks, OAM_checked_B=len(maps)*544,
                      image_sha256=images, service=service)


def main(name):
    assert name.isalnum()
    dest = OUT/name
    dest.mkdir(parents=True)
    program = bytes.fromhex(column.PROGRAM.read_text())
    boot = bytes.fromhex((column.CLIENT/'sink-program.hex').read_text())
    assert len(program) == 7168 and program[:5120] == boot[:5120]
    cart = bytearray((column.CLIENT/'sink165.sfc').read_bytes())
    cart[:len(program)] = program
    rom = dest/'client.sfc'
    rom.write_bytes(cart)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = dict(pool.map(lambda prefix: run(dest, prefix, rom), PREFIXES))
    literal = results['literal']
    for case, result in results.items():
        assert result['display_acks'] == literal['display_acks']
        assert result['image_sha256'] == literal['image_sha256']
        if case == 'literal':
            continue
        for reference, candidate in zip(literal['service'], result['service'], strict=True):
            assert reference['g'] == candidate['g']
            candidate['extra_busy_ticks'] = candidate['busy_ticks']-reference['busy_ticks']
            candidate['extra_span_ticks'] = candidate['span_ticks']-reference['span_ticks']
            candidate['saved_E1_B'] = reference['E1_B']-candidate['E1_B']
    report = dict(program_sha256=sha256(program).hexdigest(), master_hz=column.MASTER,
                  cases=results, scope='Packed M5U synthetic one-head MMIO, no SPI or ARM timing.')
    (dest/'result.json').write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    main(sys.argv[1])
