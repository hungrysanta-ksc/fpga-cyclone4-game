# SPDX-License-Identifier: MIT
"""Verify the local DQ4 journal and replay slot 1 through linked ARM/FatFS."""
import argparse
import json
from pathlib import Path
from struct import Struct, pack
from zlib import crc32

from check_ff12_slot1066 import boot, fat16, install, install_file, load


ROM_NAME = 'Dragon Quest IV (K1.2).nes'
ROM_CRC = 0x9ac62bb9
ROM_BYTES = 0x100000
HEADER = Struct('<9I')
BANKS = ('0b', '1a', '1b', '2a', '2b')
PROBES = Path(__file__).resolve().parents[2] / 'probes'


def verify_bank(key, raw):
    payload = raw[HEADER.size:]
    slot = int(key[0])
    expected_bytes = 22280 if slot else 8192
    if len(payload) != expected_bytes:
        raise ValueError(f'{key} has an invalid payload length')
    magic, schema, rom_crc, rom_bytes, slot_id, size, serial, body_crc, head_crc = HEADER.unpack_from(raw)
    if (magic, schema, rom_crc, rom_bytes, slot_id, size) != (
            0x5353454e, 1, ROM_CRC, ROM_BYTES, slot, expected_bytes):
        raise ValueError(f'{key} has an invalid save header')
    if crc32(raw[:HEADER.size - 4]) != head_crc or crc32(payload) != body_crc:
        raise ValueError(f'{key} has a CRC mismatch')
    return dict(generation=serial, payload_bytes=size, payload_crc32=f'{body_crc:08x}')


def replay(root, mode, files, images, selected):
    card = fat16()
    installer = boot(root, mode, card, ROM_NAME)
    for index, (key, path) in enumerate(files.items()):
        write = install_file if index else install
        write(installer, images[key], path.name)
    before_restore = bytes(card)

    machine = boot(root, mode, card, ROM_NAME)
    machine.rom(ROM_CRC)
    for name, value in (('nes_board_id', b'\x84'), ('nes_cart_battery', b'\x02'),
                        ('nes_cart_bytes', pack('<I', ROM_BYTES))):
        machine.u.mem_write(machine.sym[name], value)
    expected = images[selected][HEADER.size:]
    machine.state = bytearray(len(expected))
    if not load(machine, 0) or machine.flags or machine.state != expected:
        raise ValueError(f'{mode} did not restore and resume the selected slot 1 payload')
    if machine.writes or before_restore != card:
        raise ValueError(f'{mode} modified the in-memory FAT16 image while restoring')
    return dict(restore_and_resume=True, payload_matches=True, card_sectors_written=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--downloads', type=Path, default=Path.home() / 'Downloads')
    parser.add_argument('--motion', type=Path, default=PROBES / 'nes-window1430/motion',
                        help='directory containing debug/link and release/link')
    args = parser.parse_args()

    rom = (args.downloads / 'test' / ROM_NAME).read_bytes()
    if len(rom) != ROM_BYTES + 16 or rom[:4] != b'NES\x1a' or crc32(rom) != ROM_CRC:
        raise ValueError('ROM identity differs from the requested K1.2 cartridge')
    files = {key: args.downloads / f'{ROM_CRC:08x}-{ROM_BYTES:x}-{key}-Dragon Que.nsv' for key in BANKS}
    images = {key: path.read_bytes() for key, path in files.items()}
    banks = {key: verify_bank(key, raw) for key, raw in images.items()}
    # The ARM journal compares (int32_t)(b - a) > 0, with bank A winning ties.
    delta = (banks['1b']['generation'] - banks['1a']['generation']) & 0xffffffff
    selected = '1b' if 0 < delta < 0x80000000 else '1a'
    results = {mode: replay(args.motion, mode, files, images, selected) for mode in ('debug', 'release')}
    if any(path.read_bytes() != images[key] for key, path in files.items()):
        raise ValueError('a user save changed between initial and final reads')
    print(json.dumps(dict(rom_crc32=f'{ROM_CRC:08x}', rom_payload_bytes=ROM_BYTES,
                          banks=banks, selected_slot_1=selected, arm=results,
                          user_saves_unchanged=True), separators=(',', ':')))


if __name__ == '__main__':
    main()
