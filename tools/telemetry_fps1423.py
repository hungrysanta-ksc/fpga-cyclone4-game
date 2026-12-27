# SPDX-License-Identifier: MIT
"""Share twelve debug samples between consecutive ACKs and three peak windows."""


def apply(src):
    """Install on the copied 1422 debug link, preserving the full ACK ledger."""
    f = src / 'nes_native_runtime165.c'
    code = f.read_text()
    begin = code.index('   /* Slots 0..8 and 9..10 follow consecutive display receipts.')
    end = code.index('   uint32_t *peak=', begin)
    code = code[:begin] + """   /* Slots 0..6 and 7..8 follow consecutive display receipts.
    * Slots 9..11 retain one maximum each. Slot 12 skips detailed sampling. */
   unsigned slot=last1374-4942u<200 && ptrcache[1861]<7 ? ptrcache[1861]++ :
      last1374-1084u<32 && ptrcache[1862]<2 ? 7+ptrcache[1862]++ :
      last1374-3800u<100 ? 9 : last1374-5795u<14 ? 10 : last1374-5809u<14 ? 11 : 12;
""" + code[end:]
    guard = '(slot<11 || last1374-3800u<100)'
    assert code.count(guard) == 1
    f.write_bytes(code.replace(guard, 'slot<12').encode())


def test(arm):
    """Check the linked debug image and its decoder using synthetic ACK timings."""
    import struct
    from check_nes_hybrid1275 import W
    from stream_fps1417 import Trial, layout, blocks, frame
    from decode_cart1155 import ack_cycles, decode

    class Meter(Trial):
        extra = 0

        def transfer(self, u, addr, size, user):
            stamp = self.extra + (1 + len(self.calls)) * 2048
            u.mem_write(0xe0001004, struct.pack('<I', stamp))
            super().transfer(u, addr, size, user)

    m = Meter(arm, 'debug', layout(arm, 'debug'))
    blank = [[0]*33, [0]*224, [], [], [0]*224, [15]*32, [], []]
    seq = [blocks(blank, generation=g) for g in range(1, 9)]
    ticks = ([1]*7 + [1083, 1084, 1092, 1095, 3799, 3800, 3860, 3900, 4941]
             + list(range(4942, 4962))
             + [5794, 5795, 5802, 5805, 5808, 5809, 5815, 5819, 5822, 5823])
    for i in range(len(ticks)-8):
        seq.append(blocks(frame(2988+2*(i % 11)), generation=len(seq)+1))
    m.restart(seq)
    m.uc.mem_write(m.symbols['nes_board_id'], b'\xa4')
    m.uc.mem_write(W-16, bytes.fromhex('02 48 70 47'))
    m.uc.ctl_remove_cache(W-16, W)
    cache = m.symbols['ptrcache']
    # Deliberately oversized gaps outside each window and past the sample caps.
    # The gap at 5809 exceeds the first peak and belongs only to the second.
    bumps = dict.fromkeys((1083, 1095, 3799, 3900, 4941, 4949, 4961, 5794, 5823), 12)
    bumps.update({1092: 4, 3860: 4, 5795: 2, 5802: 4, 5808: 6,
                  5809: 7, 5815: 9, 5822: 10})
    ledger = []
    prev = 0
    expect = [0]*12
    selected = {1084: 7, 1092: 8, 3800: 9, 3860: 9, 5795: 10, 5802: 10, 5808: 10,
                5809: 11, 5815: 11, 5822: 11}
    selected.update({4942+i: i for i in range(7)})
    for g, tick in enumerate(ticks, 1):
        m.extra += bumps.get(tick, 0) * 1_000_000
        m.uc.mem_write(W-4, struct.pack('<I', tick))
        assert m.play_frame(g)
        now, = struct.unpack('<I', m.uc.mem_read(cache+4*1856, 4))
        ledger.append((((now >> 11) - (prev >> 11)) & 0xffff) << 11)
        prev = now
        if tick in selected:
            expect[selected[tick]] = g
        peaks = m.uc.mem_read(cache+7040, 12*32)
        serials = [struct.unpack_from('<H', peaks, 32*i+4)[0] for i in range(12)]
        assert serials == expect, (tick, serials, expect)

    data = m.uc.mem_read(cache, 7616)
    struct.pack_into('<8I', data, 0, 0x3531425a, 1423, g, 0, 84000000, 0, 0, g)
    struct.pack_into('<I', data, 464, g)
    struct.pack_into('<I', data, 1568+1400, g)
    struct.pack_into('<H', data, 1568+1412, g)
    assert ack_cycles(data, g, 1423) == tuple(ledger)
    assert all(ledger[16:36]) and len(ledger[16:36]) == 20
    result = decode(data, board=164)
    assert result['late_samples'] == 7 and result['early_samples'] == 2
    assert len(result['peaks']) == 12
    for i, peak in enumerate(result['peaks']):
        probe = peak['tile_probe']
        assert peak['slot'] == i and peak['frame'] == expect[i]
        assert probe['first_e9_ms'] and probe['last_receipt_ms'] >= probe['first_e9_ms']
        assert probe['map_rows'] > 0, peak
    struct.pack_into('<I', data, (1868+3*11)*4, 65)
    try:
        decode(data, board=164)
    except ValueError as exc:
        assert str(exc) == 'tile probe range'
    else:
        raise AssertionError('invalid map count accepted')
    print('PASS 1423 seven of twenty late ACKs, two early ACKs, three distinct peaks', expect)
    return expect


if __name__ == '__main__':
    import sys
    from pathlib import Path
    test(Path(sys.argv[1]).resolve())
