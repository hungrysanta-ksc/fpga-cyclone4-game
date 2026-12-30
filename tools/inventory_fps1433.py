# SPDX-License-Identifier: MIT
"""Enumerate linked menu dispatch, then exercise real header selection for every image."""
import argparse
from hashlib import sha256
import json
from zipfile import ZipFile

from check_surom1085 import Machine, classify, drive
from prepare_fps1432 import ARM as BASE, MODES, OUT as PRIOR
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0

OUT = PRIOR.parent / 'nes-window1433'
RETIRED = {0x9a: 'nes-uorom.bi3', 0xa5: 'nes-unv.bi3'}
# Independent header examples. Mapper, PRG in 16 KiB, CHR in 8 KiB,
# wiring, optional NES 2.0 work RAM, pattern RAM and submapper.
HEADERS = {
    0x7c: (4,32,32,2), 0x7d: (4,32,0,2), 0x7e: (10,16,16,2), 0x7f: (190,16,16),
    0x80: (1,32,0,2,0x90,8), 0x81: (3,2,4), 0x82: (7,32,0), 0x83: (21,16,16),
    0x84: (5,64,0,2,0x70,7), 0x85: (1,16,0,2), 0x86: (1,32,0,2,0x90,7),
    0x87: (191,32,16,2,0x70,5), 0x88: (192,32,32,2,0x70,6), 0x89: (4,8,16,1),
    0x8a: (1,8,0), 0x8b: (4,16,16,1), 0x8c: (5,64,32,2,0x77,0), 0x8d: (24,16,16),
    0x8e: (165,32,16,2), 0x8f: (1,32,0,2,0x70,7),
    0x90: (5,32,128,2,0x70,0), 0x91: (5,64,0,2,0x70,9), 0x92: (19,16,32),
    0x93: (69,8,32), 0x94: (1,8,16), 0x95: (4,16,16), 0x96: (4,8,16),
    0x97: (4,8,32), 0x98: (4,16,32), 0x99: (4,16,32,2,0x40,0,1),
    0x9b: (3,2,16,1,0,0,2), 0x9c: (5,16,16), 0x9d: (2,16,0,3),
    0x9e: (118,16,32), 0x9f: (195,32,32),
    0xa0: (195,32,16), 0xa1: (22,8,16), 0xa2: (25,16,32),
    0xa3: (12,8,64,2), 0xa4: (2,16,0), 0xa6: (69,8,16), 0xa7: (0,2,1),
    0xa8: (33,8,16), 0xa9: (159,16,16,2), 0xaa: (16,16,32,2,0x20,0,5),
    0xab: (16,16,32,0,0,0,4), 0xac: (16,8,16,0,0,0,4),
    0xad: (2,32,0,1,7,7,2), 0xae: (1,8,4), 0xaf: (11,8,16,1),
    0xb0: (7,16,0), 0xb1: (23,8,16), 0xb2: (23,16,32), 0xb3: (25,8,16),
    0xb4: (85,16,32), 0xb5: (5,32,0,2,0x70,7), 0xb6: (5,16,0,1,7,10),
    0xb7: (5,32,64,2,0x70,0), 0xb8: (5,64,0,2,0x70,12), 0xb9: (5,64,0,2,0x80,12),
    0xba: (153,32,0,2,0x70,7), 0xbb: (5,64,0,2,0x77,7), 0xbc: (5,64,64,3,0x70,0),
    0xbd: (176,32,32,2,0x80,7), 0xbe: (19,32,0,3,0x70,12), 0xbf: (268,64,0,2,0x70,10),
    0xc0: (26,16,32,2), 0xc1: (5,64,0,2,0x90,7), 0xc2: (18,8,16),
    0xc3: (65,8,16), 0xc4: (73,8,0,1),
}


def header(mapper, prg, chr_, wiring=0, work=None, pattern=0, sub=0):
    nes2 = work is not None
    return b'NES\x1a' + bytes((prg, chr_, (mapper & 15) << 4 | wiring,
        (mapper & 240) | (8 if nes2 else 0), sub << 4 | mapper >> 8, 0,
        work or 0, pattern, 0, 0, 0, 0))


def inventory(root, mode):
    src = root / mode / 'link/src'
    firmware = (src / 'obj-nes-100/firmware.stm').read_bytes()
    with ZipFile(PRIOR / 'handoff' / f'NES-1432-{mode.upper()}-SD-ROOT.zip') as z:
        installed = {f.split('/')[-1] for f in z.namelist()
                     if f.startswith('sd2snes/nes-') and f.endswith('.bi3')}
        assert (z.read('sd2snes/firmware.stm') == firmware) == (root == BASE)
    m = Machine(src, drive(header(0, 2, 1) + bytes(40960)))
    u = m.u
    u.mem_map(0xe000e000, 4096)
    reset = bytes(u.mem_read(0x20000000, 65536))
    menu, = [k for k in m.sym if k.startswith('nes_menu_select_rom')]
    reader, = [k for k in m.sym if k.startswith('read_cart_profile')]

    def choose(want):
        # Reset the FAT sector cache as well as all menu state for each input.
        u.mem_write(0x20000000, reset)
        u.mem_write(m.sym['file_lfn'], b'0:/test.nes\0')
        ok = m.call(menu, m.sym['file_lfn'])
        board = u.mem_read(m.sym['nes_board_id'], 1)[0]
        assert board == (want if ok else 0), (mode, want, board, ok)
        if not ok:
            return None
        name = bytes(u.mem_read(m.sym['nes_board_file'], 32)).split(b'\0')[0].decode()
        assert name.startswith('/sd2snes/nes-') and name.endswith('.bi3')
        return name.rsplit('/', 1)[1]

    # Force only the reader's return value to test the linked dispatch bounds.
    # This exposes two retired names, even though no header selects them.
    def substitute(cpu, pc, size, fn):
        if fn == reader:
            cpu.reg_write(UC_ARM_REG_R0, index)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    hooks = []
    for fn in (reader, 'snes_menu_errmsg'):
        at = m.sym[fn] & ~1
        hooks.append(u.hook_add(UC_HOOK_CODE, substitute, fn, at, at))
    dispatch = {}
    for index in range(256):
        name = choose(index)
        if name is not None:
            dispatch[index] = name
        u.mem_write(m.sym['nes_board_id'], bytes((index,)))
        assert m.call('nes_checkpoint_available') == int(name is not None)
    for hook in hooks:
        u.hook_del(hook)
    assert set(dispatch) == HEADERS.keys() | RETIRED.keys()
    assert {i: v for i, v in dispatch.items() if v not in installed} == RETIRED
    active = {i: f for i, f in dispatch.items() if f in installed}
    assert set(active.values()) == installed and len(installed) == 37
    # No hooks on the classifier or on the chooser for these positive cases.
    for board, image in active.items():
        h = header(*HEADERS[board])
        length = 16 + h[4] * 16384 + h[5] * 8192
        selected = classify(m, h, length)
        assert selected == board, (mode, hex(board), hex(selected))
        assert all(not classify(m, h, length + d) for d in (-1, 1))
        m.disk = drive(h + bytes(length - 16))
        assert choose(board) == image, (mode, hex(board), image)
    for pages in (2, 4, 8, 16):
        for vertical in (0, 1):
            assert classify(m, header(2, pages, 0, vertical), 16 + pages*16384) == 0xa4
    assert not m.writes
    print('PASS', root.parent.name, mode, len(active), 'IDs', len(installed), 'images', flush=True)
    return active, dict(firmware_sha256=sha256(firmware).hexdigest(), dispatch_inputs=256,
                        checkpoints_enabled=len(dispatch), valid_headers=len(active),
                        size_rejections=len(active)*2, legacy_uxrom_to_a4=8)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--arm', choices=('motion', 'whole', 'shared'))
    args = parser.parse_args()
    if not __debug__:
        parser.error('Run without -O')
    roots = {'1432': BASE}
    if args.arm:
        roots['1433'] = OUT / args.arm
    reference = None
    checks = {}
    for edition, root in roots.items():
        checks[edition] = {}
        for mode in MODES:
            active, checks[edition][mode] = inventory(root, mode)
            if reference is None:
                reference = active
            assert active == reference
    report = dict(active={f'{k:02x}': v for k, v in reference.items()},
                  retired={f'{k:02x}': v for k, v in RETIRED.items()},
                  active_count=len(reference), image_count=len(set(reference.values())),
                  checks=checks, scope='Menu and header selection only. Later full-file CRC checks and gameplay are excluded.')
    OUT.mkdir(exist_ok=True)
    dest = OUT / f"inventory-{args.arm or '1432'}.json"
    data = (json.dumps(report, indent=2) + '\n').encode()
    if not dest.exists():
        dest.write_bytes(data)
    assert dest.read_bytes() == data, 'Preserve the existing inventory before rerunning a changed build'


if __name__ == '__main__':
    main()
