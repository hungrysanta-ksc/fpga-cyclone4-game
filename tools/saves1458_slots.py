# SPDX-License-Identifier: MIT
"""Import real, legacy slot payloads on isolated FAT images and check both generations."""
from nes_library1458 import paths, rom
from struct import pack, unpack_from
from zlib import crc32
import json
import sys

from reload_cart1456 import Boot, fat16
from saves1458_test import directory, NEW, PREVIOUS, OUT

CASES = [
    ('c8fd5dbf', 'nes2'), ('7cc9c669', 'nes2'), ('e2091500', 'nes8'), ('9ac62bb9', 'test'),
]


def run(mode, key, folder):
    selected = json.loads((PREVIOUS.parent/'targets.json').read_bytes())['boards']
    game = next(x for rows in selected.values() for x in rows if x['crc32'] == key and x['folder'] == folder)
    image = rom(int(key, 16), game['file']).read_bytes()
    crc = crc32(image)
    size = len(image)-16
    assert crc == int(key, 16)
    inputs = {}
    for file in paths('.nsv'):
        if not file.match(f'{key}-{size:05x}-1[ab]-*.nsv'):
            continue
        b = file.read_bytes()
        assert unpack_from('<6I', b) == (0x5353454e, 1, crc, size, 1, len(b)-36)
        assert unpack_from('<II', b, 28) == (crc32(b[36:]), crc32(b[:32]))
        side = file.name.split('-')[2][-1]
        if side not in inputs or unpack_from('<I', b, 24)[0] > unpack_from('<I', inputs[side], 24)[0]:
            inputs[side] = b
    best = max(inputs, key=lambda k: unpack_from('<I', inputs[k], 24)[0])
    block = inputs[best]
    body = block[36:]
    serial = unpack_from('<I', block, 24)[0]
    disk = fat16()

    def mount(root):
        m = Boot(root/mode, disk)
        m.rom(crc)
        m.state = bytearray(len(body))
        m.u.mem_write(m.sym['nes_board_id'], bytes([int(game['id'], 16)]))
        m.u.mem_write(m.sym['nes_cart_battery'], bytes([image[6] & 2]))
        m.u.mem_write(m.sym['nes_cart_bytes'], pack('<I', size))
        m.u.mem_write(m.sym['nes_prg_bytes'], pack('<I', image[4]*16384))
        m.u.mem_write(m.sym['selected_rom'], game['file'].encode()+b'\0')
        return m

    m = mount(PREVIOUS)
    for side in 'ab' if 'b' in inputs else 'a':
        m.state[:] = inputs.get(side, block)[36:]
        if side not in inputs:
            m.state[-1] ^= 1
        assert m.call('nes_menu_state_io', 1, 0, live=True) == 1
        assert m.call('nes_menu_state_resume') == 1
    old = directory(disk)
    for side, real in inputs.items():
        name = f'/sd2snes/nesstate/{key}-{size:05x}-1{side}-{game["file"][:10]}.nsv'
        pos = old[name]
        # The saved payload must already match. Reinstate original generation + header.
        assert disk[pos+36:pos+len(real)] == real[36:]
        disk[pos:pos+36] = real[:36]
        assert disk.count(real) == 1
    m = mount(NEW)
    m.command(1)
    m.command(0x20)
    assert m.call('nes_restore_boot_battery') == 1 and not m.writes and m.state == body
    if m.flags:
        assert m.display([0x41,3]) and not m.flags
    m = mount(NEW)
    m.state[:] = body
    m.state[-1] ^= 1
    assert m.call('nes_menu_state_io', 1, 0, live=True) == 1
    assert m.call('nes_menu_state_resume') == 1
    next_side = 'a' if best == 'b' else 'b'
    filename = f'/sd2snes/nesstate/{game["file"][:-4]} [{key}-{size:05x}].slot1{next_side}.nsv'
    after = directory(disk)
    assert after.keys()-old.keys() == {filename} and all(disk.count(x) == 1 for x in inputs.values())
    assert unpack_from('<I', disk, after[filename]+24)[0] == serial+1
    again = mount(NEW)
    assert again.restore() and not again.writes and again.state == m.state
    return dict(previous=serial, latest=serial+1, payload=len(body), filename=filename)


if __name__ == '__main__':
    root = OUT/'saves'
    root.mkdir(parents=True, exist_ok=True)
    for mode in sys.argv[1:] or ['debug','release']:
        data = {}
        for item in CASES:
            data[item[0]] = run(mode, *item)
            print(mode, item[0], data[item[0]], flush=True)
        (root/f'{mode}-slots.json').write_text(json.dumps(data, indent=2)+'\n')
