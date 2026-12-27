# SPDX-License-Identifier: MIT
"""Keep the steady ACK ledger and reuse the existing twelve debug records."""


def apply(src):
    f = src / 'nes_native_runtime165.c'
    code = f.read_text()
    begin = code.index('   /* Two boot samples, two consecutive transition frames')
    end = code.index('   uint32_t *peak=', begin)
    code = code[:begin] + """   /* Sample after final ACK only. Ten successive display receipts from
    * 49.42 s, then one maximum in each of [57.50,58) and [58,58.60). */
   unsigned slot=last1374-4942u<200 && ptrcache[1861]<10 ? ptrcache[1861]++ :
      10+(last1374>=5800);
""" + code[end:]
    guard = '   if(now-prev>peak[0]){'
    assert code.count(guard) == 1
    code = code.replace(guard, '   if((slot<10 || last1374-5750u<110) && now-prev>peak[0]){')
    f.write_bytes(code.encode())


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
    ticks = [1]*7 + [4941] + list(range(4942, 4953)) + [5749, 5750, 5799, 5800, 5859, 5860]
    for i in range(len(ticks)-8):
        seq.append(blocks(frame(2988+2*(i % 11)), generation=len(seq)+1))
    m.restart(seq)
    m.uc.mem_write(m.symbols['nes_board_id'], b'\xa4')
    m.uc.mem_write(W-16, bytes.fromhex('02 48 70 47'))
    m.uc.ctl_remove_cache(W-16, W)
    for g, tick in enumerate(ticks, 1):
        # Oversized out-of-window intervals must never displace a chosen sample.
        if tick in (4941, 4952, 5749, 5860):
            m.extra += 8_000_000
        elif tick in (5799, 5800):
            m.extra += 4_000_000
        m.uc.mem_write(W-4, struct.pack('<I', tick))
        assert m.play_frame(g)
        if tick in (4941, 4952, 5749, 5750, 5799, 5800, 5859, 5860):
            peaks = m.uc.mem_read(m.symbols['ptrcache']+7040, 12*32)
            serials = [struct.unpack_from('<H', peaks, 32*i+4)[0] for i in range(12)]
            expect = [0]*10 if tick < 4942 else list(range(9, 19))
            expect += [0 if tick < 5750 else 21 if tick < 5799 else 22, 23 if tick >= 5800 else 0]
            assert serials == expect, (tick, serials)
    data = m.uc.mem_read(m.symbols['ptrcache'], 7616)
    struct.pack_into('<8I', data, 0, 0x3531425a, 1420, g, 0, 84000000, 0, 0, g)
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
    print('PASS 1420 ten ACKs and two late peaks', expect)
    return expect


if __name__ == '__main__':
    import sys
    from pathlib import Path
    test(Path(sys.argv[1]).resolve())
