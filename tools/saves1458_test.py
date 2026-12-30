# SPDX-License-Identifier: MIT
"""Run the old and new linked NES save routines on shared scratch FAT16 volumes."""
from pathlib import Path
from struct import pack, unpack_from
from zlib import crc32
import json
import sys

from check_ff3_sd1043 import Machine, fat16, UC_ARM_REG_R1
from prepare_cart1457 import ARM as PREVIOUS

OUT = PREVIOUS.parents[1]/'nes-window1458'
NEW = OUT/'candidate'
ORIGINAL = 'test/Dragon Quest IV (K1.2).nes'
TITLE = 'Super Long Test Name - Slot Record, Rev 2.5 (U) [!].nes'
GAME = 0x9ac62bb9
IO = 0xffffffff


def directory(disk):
    """Decode the scratch disk independently, following chained FAT16 directories."""
    files = {}

    def chain(cluster):
        if not cluster:
            yield from range(129*512, 161*512, 32)
            return
        seen = set()
        while cluster < 0xfff8:
            assert cluster >= 2 and cluster not in seen
            seen.add(cluster)
            pos = (159+cluster)*512
            yield from range(pos, pos+512, 32)
            cluster = unpack_from('<H', disk, 512+cluster*2)[0]

    def walk(name, first):
        lfn = b''
        for pos in chain(first):
            e = disk[pos:pos+32]
            if not e[0]:
                break
            if e[0] == 229:
                lfn = b''
                continue
            if e[11] == 15:
                lfn = bytes(e[1:11]+e[14:26]+e[28:32])+lfn
                continue
            if lfn:
                leaf = lfn.decode('utf-16-le').split('\0')[0]
            else:
                leaf = e[:8].decode('ascii').rstrip()
            lfn = b''
            if leaf in ('.', '..'):
                continue
            path = name+'/'+leaf
            cluster = unpack_from('<H', e, 26)[0]
            if e[11] & 16:
                assert cluster >= 2
                walk(path.lower(), cluster)
            else:
                assert path not in files
                files[path] = (159+cluster)*512
    walk('', 0)
    return files


def content(slot, seed):
    buf = bytearray((seed+j*31+(j>>7)) & 255 for j in range(22280 if slot else 8192))
    if slot:
        buf[:8] = pack('<II', 0, len(buf)//4)
        buf[14] &= 252
    return bytes(buf)


def expect(title, slot, bank, rom=GAME):
    marker = f'slot{slot}{bank}' if slot else 'sram-'+bank
    directory = 'nesstate' if slot else 'saves/nes'
    tail = f' [{rom:08x}-100000].{marker}.nsv'
    return '/sd2snes/'+directory+'/'+title[:-4][:253-len(tail)]+tail


def legacy(slot, bank, tagged):
    suffix = '-Dragon Que' if tagged else ''
    return f'/sd2snes/nesstate/{GAME:08x}-100000-{slot}{bank}{suffix}.nsv'


class Bank(Machine):
    def __init__(self, root, disk, rom, path):
        self.cut = None
        self.trace = []
        super().__init__(root/'link/src', disk)
        self.rom(rom)
        def put(name, value):
            self.u.mem_write(self.sym[name], value)
        put('nes_board_id', b'\x84')
        put('nes_cart_battery', b'\x02')
        put('nes_cart_bytes', pack('<I', 0x100000))
        put('nes_prg_bytes', pack('<I', 0x80000))
        path = path.encode('cp1252')+b'\0'
        assert len(path) <= 258
        put('selected_rom', path)
        self.state = bytearray(22280)

    def hook(self, u, pc, size, name):
        if name == 'disk_write':
            self.trace.append(bytes(u.mem_read(u.reg_read(UC_ARM_REG_R1), 4)))
            if self.cut == len(self.trace):
                raise InterruptedError('power cut')
        return super().hook(u, pc, size, name)


def check(mode):
    free = []
    def transfer(disk, slot, seed, *, save=False, old=False, title=TITLE, crc=GAME,
                 expected=1, cut=None):
        root = (PREVIOUS if old else NEW)/mode
        m = Bank(root, disk, crc, title)
        payload = content(slot, seed)
        data = m.state if slot else m.battery
        if save:
            data[:] = payload
        m.cut = cut
        rc = m.call('nes_menu_state_io', slot, int(not save), live=True)
        assert rc == expected, (mode, slot, seed, save, old, title, hex(rc), directory(disk))
        if not old:
            free.append(m.free)
        if not save:
            assert m.writes == 0 and bytes(data) == (payload if rc == 1 else bytes(len(data)))
        if rc == 1:
            assert m.call('nes_menu_state_resume') == 1
        return m.trace

    # Simulate the immediately preceding and the older, label-free layout.
    disk = fat16()
    for slot in [0, 1]:
        transfer(disk, slot, 1, save=True, old=True, title='')
        transfer(disk, slot, 2, save=True, old=True, title=ORIGINAL)
        transfer(disk, slot, 2)
        print(mode, 'legacy read', slot, flush=True)
    old = directory(disk)
    assert set(old) == {legacy(i, b, b == 'b') for i in (0, 1) for b in 'ab'}, old
    old_headers = {k: bytes(disk[pos:pos+36]) for k, pos in old.items()}
    # Power failure before the new bank gets a valid header.
    before = disk[:]
    for slot in (1, 0):
        trace = transfer(disk, slot, 3, save=True)
        name = expect(TITLE, slot, 'a')
        pos = directory(disk)[name]
        assert unpack_from('<I', disk, pos+24)[0] == 3
        transfer(disk, slot, 3, title='Another Directory/New Title.nes')
        verify = before[:]
        try:
            transfer(verify, slot, 3, save=True, cut=trace.index(b'NESS')+1)
            raise AssertionError('missed power cut')
        except InterruptedError:
            pass
        transfer(verify, slot, 2)
        transfer(disk, slot, 4, save=True)
        transfer(disk, slot, 4)
        bad = disk[:]
        pos = directory(bad)[expect(TITLE, slot, 'b')]
        bad[pos+36] ^= 1
        transfer(bad, slot, 3)
        bad[directory(bad)[name]+36] ^= 1
        transfer(bad, slot, 2)
        print(mode, 'migration, power cut, cross-layout CRC fallback', slot, flush=True)
        before = disk[:]
    assert all(bytes(disk[old[k]:old[k]+36]) == h for k, h in old_headers.items())
    # Same visible name, distinct ROM content. Check maximum components and slot 4.
    transfer(disk, 1, 7, crc=GAME+1, expected=0)
    transfer(disk, 1, 7, crc=GAME+1, save=True)
    transfer(disk, 1, 7, crc=GAME+1)
    transfer(disk, 1, 4)
    assert expect(TITLE, 1, 'a', GAME+1) in directory(disk)
    long = 'Café. '+'x'*245+'.nes'
    assert len(long) == 255
    transfer(disk, 4, 5, title='/'+long, save=True)
    transfer(disk, 4, 5, title='/'+long)
    transfer(disk, 4, 5, title=ORIGINAL)
    maximum = expect(long, 4, 'a')
    assert maximum in directory(disk) and len(maximum.split('/')[-1]) == 253
    print(mode, 'same title, slot 4, CP1252 and max LFN', flush=True)
    # The old layout may also be newer after a downgrade. Simulate differing
    # generations plus rollover; select the most recent valid header.
    def change_gen(image, name, serial):
        pos = directory(image)[name]
        image[pos+24:pos+28] = pack('<I', serial)
        image[pos+32:pos+36] = pack('<I', crc32(image[pos:pos+32]))
    change_gen(disk, legacy(1,'b',True), 5)
    transfer(disk, 1, 2)
    change_gen(disk, legacy(1,'a',False), 0xfffffffd)
    change_gen(disk, legacy(1,'b',True), 0xfffffffe)
    change_gen(disk, expect(TITLE, 1, 'a'), 0xffffffff)
    change_gen(disk, expect(TITLE, 1, 'b'), 0)
    transfer(disk, 1, 4)
    assert min(free) >= 1024
    return dict(mode=mode, minimum_live_free_bytes=min(free), calls=len(free),
                quick_path=expect(TITLE, 1, 'a'), battery_path=expect(TITLE, 0, 'b'),
                legacy_bare_and_tagged=True, cross_layout_fallback=True, power_cut=True,
                crc_collision_by_name_guard=True, max_component=253, serial_wrap=True)


if __name__ == '__main__':
    dest = OUT/'saves'
    dest.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:] or ['debug', 'release']:
        if name not in ('debug', 'release'):
            raise ValueError(name)
        data = check(name)
        (dest/f'{name}.json').write_text(json.dumps(data, indent=2)+'\n')
        print('PASS', data, flush=True)
