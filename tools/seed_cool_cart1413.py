# SPDX-License-Identifier: MIT
"""Seed the native MMC3 walker from a local play1102 trace and outer writes."""
import struct
from cool_cart1413 import OUT as ROOT, WORDS
from scene_cart1160 import adapt as external
from test_cart1102 import seed as mmc3


def seed(key, *, OUT):
    meta, data = (OUT / (key + '.trace')).read_bytes().split(b'\n', 1)
    r = list(map(int, meta.split()))
    assert 241 <= r[17] <= 242 and r[7] & 128 and r[8] & 24
    reg = r[19:]
    ext = bytearray(4)
    events = ROOT/'ref'/key/'events'
    for frame, addr, value in struct.iter_unpack('<HHB', events.read_bytes()):
        if 0x6000 <= addr < 0x8000 and (ext[3] & 0x90) != 0x80:
            ext[addr & 3] = value
    assert ext == b'\0\x40\0\x80', (key, ext)
    # 97 is the one-word mapper RAM region. CHR starts at 98.
    old = mmc3(key, OUT=OUT)
    state = old[:98*8] + bytearray(65536) + old[1122*8:]
    assert len(state) == WORDS*8
    size, = struct.unpack_from('<I', data, 4384)
    assert size == 8192
    work, chr_size = struct.unpack_from('<II', data, 4384+4+size)
    assert work == 0 and chr_size == 65536
    state[98*8:8290*8] = data[4384+12+size:4384+12+size+chr_size]
    assert state[8802*8:] == data[4388:4388+size]
    def put(index, value):
        struct.pack_into('<Q', state, 8*index, value)
    def get(index):
        return struct.unpack_from('<Q', state, 8*index)[0]
    put(0, (2*WORDS) << 32)
    put(2, get(2) & ~(1 << 35))  # NMI was already accepted.
    put(34, get(34) | ((reg[6] >> 6) << 58) | ((reg[7] >> 6) << 60) | (3 << 62))
    put(35, int.from_bytes(ext, 'little') | ((reg[0]&1) << 48) | ((reg[1]&1) << 49))
    return state


def adapt(tb):
    tb = tb.replace('2658', str(WORDS)).replace('5316', str(2*WORDS))
    tb = tb.replace('.chr_plane1(plane1),', '').replace('.cart_cpu_ready(cpu_valid),.cart_ppu_ready(ppu_valid),', '')
    tb = tb.replace('.CHR_RAM(0)', '.CHR_RAM(1),.DEVICE_CHR(1)')
    tb = tb.replace('pattern[pa[15:0]]', 'pattern[pa[17:0]]')
    tb = external(tb, 'gaiden')
    tb = tb.replace('k<262144', 'k<65536').replace('checkpoint[225+k/8]', 'checkpoint[98+k/8]')
    tb = tb.replace('repeat(1060000)', 'repeat(270000)')
    # The loader writes the whole mutable pattern RAM via the checkpoint.
    # No extra CHR-ROM file exists.
    tb = '\n'.join(line for line in tb.split('\n') if '$fopen("chr.bin"' not in line)
    assert 'checkpoint[98+k/8]' in tb and 'pq!==sram[pa[17:0]]' in tb
    return tb
