# SPDX-License-Identifier: MIT
"""Run the real FatFS LFN/SFN decision and ARM selector, then save through the L+R commands."""
from pathlib import Path
from struct import pack
from zlib import crc32
import json
import sys

from check_ff3_menu_arm import Player
from check_surom1085 import drive
from saves1458_test import NEW, OUT, GAME, Bank, IO, fat16, content, directory, expect

ROOT = 129*512


def media(raw, title):
    disk = drive(raw)
    sfn = b'ALIAS~1 NES'
    check = 0
    for c in sfn:
        check = (((check & 1) << 7)+(check >> 1)+c) & 255
    disk[ROOT+32:ROOT+64] = disk[ROOT:ROOT+32]
    disk[ROOT+32:ROOT+43] = sfn
    tag = bytearray(32)
    tag[0], tag[11], tag[13] = 0x41, 15, check
    text = (title+'\0').encode('utf-16-le').ljust(26, b'\xff')
    assert len(text) == 26
    tag[1:11], tag[14:26], tag[28:32] = text[:10], text[10:22], text[22:]
    disk[ROOT:ROOT+32] = tag
    return disk


def menu(mode, title, expected):
    image = (Path.home()/'Downloads/test/Dragon Quest IV (K1.2).nes').read_bytes()
    assert crc32(image) == GAME
    disk = media(image, title)
    m = Player(NEW/mode/'link/src', disk, GAME)
    m.u.mem_map(0xe000e000, 4096)
    dp, info, lfn, base = 0x08077000, 0x08077080, 0x08077100, 0x08077200
    m.u.mem_write(base, b'0:/\0')
    m.u.mem_write(info+24, pack('<II', lfn, 255))
    assert not m.call('f_opendir', dp, base)
    assert not m.call('f_readdir', dp, info)
    assert not m.call('f_closedir', dp)
    sf = bytes(m.u.mem_read(info+9, 13)).split(b'\0')[0]
    lf = bytes(m.u.mem_read(lfn, 255)).split(b'\0')[0]
    leaf = lf or sf  # filetypes.c uses the same single-byte menu rule.
    assert leaf == expected.encode('cp1252'), (lf, sf)
    name = b'0:/'+leaf+b'\0'
    ptr = m.sym['file_lfn']
    m.u.mem_write(ptr, name)
    select, = [s for s in m.sym if s.startswith('nes_menu_select_rom')]
    assert m.call(select, ptr) == 1
    assert bytes(m.u.mem_read(m.sym['selected_rom'], len(name))) == name
    m.state[:] = content(1, 6)
    m.command(1)
    m.command(0x10)
    m.command(0x20)
    saved = expect(expected, 1, 'a')
    assert saved in directory(disk), directory(disk)
    assert disk[161*512:161*512+len(image)] == image
    m2 = Bank(NEW/mode, disk, GAME, 'renamed.nes')
    assert m2.call('nes_menu_state_io', 1, 1, live=True) == 1 and m2.state == m.state
    return dict(selected=expected, saved=saved, menu_stack_free=m.free)


def guards(mode):
    for leaf in (b'bad*name.nes', b'bad\x81name.nes'):
        disk = fat16()
        m = Bank(NEW/mode, disk, GAME, '')
        m.u.mem_write(m.sym['selected_rom'], leaf+b'\0')
        m.state[:] = content(1, 6)
        assert m.call('nes_menu_state_io', 1, 0, live=True) == IO
        assert not directory(disk)
    disk = fat16()
    title = "Conflict.nes"
    for seed in (7, 8):
        m = Bank(NEW/mode, disk, GAME, title)
        m.state[:] = content(1, seed)
        assert m.call('nes_menu_state_io', 1, 0, live=True) == 1
    match = '1b'.encode('utf-16-le')
    mark = disk.find(match)
    assert mark > 0 and disk.count(match) == 1
    disk[mark+2] = ord('a')
    for load in (0, 1):
        m = Bank(NEW/mode, disk, GAME, title)
        assert m.call('nes_menu_state_io', 1, load, live=True) == IO
        assert not m.writes and not any(m.state)


if __name__ == '__main__':
    dest = OUT/'saves'
    dest.mkdir(parents=True, exist_ok=True)
    for mode in sys.argv[1:] or ['debug', 'release']:
        data = [menu(mode, 'Café (K).nes', 'Café (K).nes'), menu(mode, '한글.nes', 'ALIAS~1.NES')]
        print(mode, data, flush=True)
        guards(mode)
        (dest/f'{mode}-names.json').write_text(json.dumps(dict(menu=data, guards_pass=3), indent=2)+'\n')
        print('PASS', mode, 'two invalid names and duplicate identity', flush=True)
