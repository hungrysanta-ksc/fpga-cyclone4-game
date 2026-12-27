# SPDX-License-Identifier: MIT
"""Keep the steady ACK ledger and reuse the existing twelve debug records."""


def apply(src):
    """Install on the 1421 debug source after copying its link directory."""
    f = src / 'nes_native_runtime165.c'
    code = f.read_text()
    begin = code.index('   /* Sample after final ACK only.')
    end = code.index('   uint32_t *peak=', begin)
    code = code[:begin] + """   /* Slots 0..8 and 9..10 follow consecutive display receipts.
    * Only slot 11 uses the longest interval in its window. */
   unsigned slot=last1374-4942u<200 && ptrcache[1861]<9 ? ptrcache[1861]++ :
      last1374-1084u<32 && ptrcache[1862]<2 ? 9+ptrcache[1862]++ : 11;
""" + code[end:]
    guard = '(slot<10 || last1374-1050u<100 || last1374-3800u<100)'
    assert code.count(guard) == 1
    f.write_bytes(code.replace(guard, '(slot<11 || last1374-3800u<100)').encode())


def test(arm):
    """Exercise the linked debug image with synthetic timer ticks, not real FPS."""
    import struct
    from check_nes_hybrid1275 import W
    from stream_fps1417 import Trial, layout, blocks, frame
    from decode_cart1155 import decode

    class Meter(Trial):
        extra = 0

        def transfer(self, u, addr, size, user):
            stamp = self.extra + (1 + len(self.calls)) * 2048
            u.mem_write(0xe0001004, struct.pack('<I', stamp))
            super().transfer(u, addr, size, user)

    m = Meter(arm, 'debug', layout(arm, 'debug'))
    blank = [[0]*33, [0]*224, [], [], [0]*224, [15]*32, [], []]
    seq = [blocks(blank, generation=g) for g in range(1, 9)]
    ticks = [1]*7 + [1083, 1084, 1092, 1095, 3799, 3800, 3860, 3900, 4941] + list(range(4942, 4953)) + [5750, 5859]
    for i in range(len(ticks)-8):
        seq.append(blocks(frame(2988+2*(i % 11)), generation=len(seq)+1))
    m.restart(seq)
    m.uc.mem_write(m.symbols['nes_board_id'], b'\xa4')
    m.uc.mem_write(W-16, bytes.fromhex('02 48 70 47'))
    m.uc.ctl_remove_cache(W-16, W)
    for g, tick in enumerate(ticks, 1):
        # Oversized out-of-window intervals must never displace a chosen sample.
        if tick in (1083, 1095, 3799, 3900, 4941, 4951, 4952, 5750, 5859):
            m.extra += 8_000_000
        elif tick in (1092, 3860):
            m.extra += 4_000_000
        m.uc.mem_write(W-4, struct.pack('<I', tick))
        assert m.play_frame(g)
        if tick in (1083, 1084, 1092, 1095, 3799, 3800, 3860, 3900, 4941, 4950, 4951, 4952, 5750, 5859):
            peaks = m.uc.mem_read(m.symbols['ptrcache']+7040, 12*32)
            serials = [struct.unpack_from('<H', peaks, 32*i+4)[0] for i in range(12)]
            expect = [0]*9 if tick < 4942 else list(range(17, 26))
            expect += [0 if tick < 1084 else 9, 0 if tick < 1092 else 10,
                       0 if tick < 3800 else 13 if tick < 3860 else 14]
            assert serials == expect, (tick, serials)
    data = m.uc.mem_read(m.symbols['ptrcache'], 7616)
    struct.pack_into('<8I', data, 0, 0x3531425a, 1422, g, 0, 84000000, 0, 0, g)
    struct.pack_into('<I', data, 464, g)
    struct.pack_into('<I', data, 1568+1400, g)
    struct.pack_into('<H', data, 1568+1412, g)
    result = decode(data, board=164)
    assert result['late_samples'] == 9 and result['early_samples'] == 2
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
    print('PASS 1422 nine late ACKs, two early ACKs and one cut peak', expect)
    return expect


if __name__ == '__main__':
    import sys
    from pathlib import Path
    test(Path(sys.argv[1]).resolve())
