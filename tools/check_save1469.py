# SPDX-License-Identifier: MIT
"""Run the linked ARM journal against a FAT16 image. Never use player files."""
from struct import pack_into, unpack_from
from zlib import crc32
import json
import sys

from prepare_save1469 import BASE, OUT
from saves1458_test import Bank, GAME, IO, TITLE, content, directory, expect, fat16

TARGET = GAME + 1


def rename(disk, slot, side):
    """Change only the last CRC digit of the FAT long name, keeping its SFN."""
    old = expect(TITLE, slot, side)
    new = expect(TITLE, slot, side, TARGET)
    start = directory(disk)[old]
    leaf = old.split('/')[-1]
    index = leaf.index(f'{GAME:08x}') + 7
    # Find the short entry by its file cluster, then index back into its LFN.
    entries = [i for i in range(161*512, start, 32)
               if disk[i+11] == 32 and unpack_from('<H', disk, i+26)[0] == start//512-159]
    assert len(entries) == 1
    entry = entries[0]
    for _ in range(1+index//13):
        if entry % 512 == 0:  # long names can span nonadjacent directory clusters
            current = entry//512-159
            prev, = [c for c in range(2, 16384) if unpack_from('<H', disk, 512+2*c)[0] == current]
            entry = (160+prev)*512
        entry -= 32
    assert disk[entry+11] == 15
    offset = entry + (1,3,5,7,9,14,16,18,20,22,24,28,30)[index % 13]
    assert disk[offset] == ord(leaf[index])
    disk[offset] = ord(new.split('/')[-1][index])
    assert directory(disk)[new] == start and old not in directory(disk)
    return start


def check(mode):
    free = []

    def run(disk, slot, seed, *, save=False, rom=TARGET, base=False, rc=1, cut=None):
        m = Bank((BASE if base else OUT)/'trial'/mode, disk, rom, TITLE)
        data = m.state if slot else m.battery
        payload = content(slot, seed)
        if save:
            data[:] = payload
        m.cut = cut
        result = m.call('nes_menu_state_io', slot, int(not save), live=True)
        assert result == rc, (mode, slot, seed, save, base, hex(result), hex(rc))
        if not save:
            assert not m.writes and bytes(data) == (payload if rc == 1 else bytes(len(data)))
        if rc == 1:
            assert m.call('nes_menu_state_resume') == 1
        if not base:
            free.append(m.free)
        return m.trace

    disk = fat16()
    run(disk, 0, 1, save=True, rom=GAME, base=True)
    run(disk, 0, 1, rc=0)  # no automatic search across ROMs
    pair = disk[:]
    run(pair, 0, 7, save=True, rom=GAME, base=True)
    rename(pair, 0, 'a')
    second = rename(pair, 0, 'b')
    run(pair, 0, 7)
    pair[second+8] ^= 1
    run(pair, 0, 1)
    a = rename(disk, 0, 'a')
    run(disk, 0, 1, base=True, rc=IO)
    run(disk, 0, 1)
    print(mode, 'renamed SRAM accepted only by 1469', flush=True)
    for offset, value in [(0, 0), (4, 2), (12, 0x80000), (16, 1), (20, 4096)]:
        bad = disk[:]
        pack_into('<I', bad, a+offset, value)
        pack_into('<I', bad, a+32, crc32(bad[a:a+32]))
        run(bad, 0, 1, rc=IO)
    for offset in (8, 36):
        bad = disk[:]
        bad[a+offset] ^= 1
        run(bad, 0, 1, rc=IO)
    before = disk[:]
    trace = run(disk, 0, 2, save=True)
    b = directory(disk)[expect(TITLE, 0, 'b', TARGET)]
    assert unpack_from('<I', disk, b+8)[0] == TARGET
    assert unpack_from('<I', disk, b+24)[0] == 2
    assert disk[a:a+36] == before[a:a+36]
    run(disk, 0, 2)
    disk[b+36] ^= 1
    run(disk, 0, 1)
    try:
        run(before, 0, 2, save=True, cut=trace.index(b'NESS')+1)
        raise AssertionError('missed interruption')
    except InterruptedError:
        pass
    run(before, 0, 1)
    print(mode, 'header, CRC, new generation, fallback and power cut OK', flush=True)
    for slot in range(1, 5):
        image = fat16()
        run(image, slot, 3, save=True, rom=GAME)
        run(image, slot, 3, rom=GAME)
        rename(image, slot, 'a')
        run(image, slot, 3, rc=IO)
        print(mode, 'checkpoint', slot, 'strict', flush=True)
    assert min(free) >= 1024
    return dict(calls=len(free), min_free_bytes=min(free), renamed_sram={'1468':False,'1469':True},
                rejected=['magic','schema','rom_bytes','slot','bytes','header_crc','data_crc'],
                strict_slots=[1,2,3,4], new_rom_on_write=True, renamed_pair=True,
                fallback=True, power_cut=True)


if __name__ == '__main__':
    for mode in sys.argv[1:] or ('debug', 'release'):
        assert mode in ('debug', 'release')
        (OUT/f'{mode}-save.json').write_text(json.dumps(check(mode), indent=2))
