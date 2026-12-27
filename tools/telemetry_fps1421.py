# SPDX-License-Identifier: MIT
"""Keep the steady ACK ledger and reuse the existing twelve debug records."""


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
    ticks = [1]*7 + [1049,1050,1095,1150,3799,3800,3860,3900,4941] + list(range(4942,4953)) + [5750,5859]
    for i in range(len(ticks)-8):
        seq.append(blocks(frame(2988+2*(i % 11)), generation=len(seq)+1))
    m.restart(seq)
    m.uc.mem_write(m.symbols['nes_board_id'], b'\xa4')
    m.uc.mem_write(W-16, bytes.fromhex('02 48 70 47'))
    m.uc.ctl_remove_cache(W-16, W)
    for g, tick in enumerate(ticks, 1):
        # Oversized out-of-window intervals must never displace a chosen sample.
        if tick in (1049, 1150, 3799, 3900, 4941, 4952, 5750, 5859):
            m.extra += 8_000_000
        elif tick in (1095, 3860):
            m.extra += 4_000_000
        m.uc.mem_write(W-4, struct.pack('<I', tick))
        assert m.play_frame(g)
        if tick in (1049, 1050, 1095, 1150, 3799, 3800, 3860, 3900, 4941, 4952, 5750, 5859):
            peaks = m.uc.mem_read(m.symbols['ptrcache']+7040, 12*32)
            serials = [struct.unpack_from('<H', peaks, 32*i+4)[0] for i in range(12)]
            expect = [0]*10 if tick < 4942 else list(range(17, 27))
            expect += [0 if tick < 1050 else 9 if tick < 1095 else 10,
                       0 if tick < 3800 else 13 if tick < 3860 else 14]
            assert serials == expect, (tick, serials)
    data = m.uc.mem_read(m.symbols['ptrcache'], 7616)
    struct.pack_into('<8I', data, 0, 0x3531425a, 1421, g, 0, 84000000, 0, 0, g)
    struct.pack_into('<I', data, 464, g)
    struct.pack_into('<I', data, 1568+1400, g)
    struct.pack_into('<H', data, 1568+1412, g)
    result = decode(data, board=164)
    assert result['late_samples'] == 10 and len(result['peaks']) == 12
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
    print('PASS 1421 ten ACKs and two cut peaks', expect)
    return expect


if __name__ == '__main__':
    import sys
    from pathlib import Path
    test(Path(sys.argv[1]).resolve())
