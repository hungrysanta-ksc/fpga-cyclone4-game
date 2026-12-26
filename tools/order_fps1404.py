# SPDX-License-Identifier: MIT
"""Exercise the linked ARM batch inserter. Check record bytes independently of the sort."""
from replay_fps1404 import OUT, Timed, flow, json, sys
from struct import pack, unpack_from
from random import Random


def test(root, mode):
    layout = flow.layout(root, mode)
    s = layout['nes_plan200']
    assert layout['nes_plan191']['size'] == 42
    arm = Timed(root, mode, layout)
    p, q = 0x20036000, 0x20037000
    tail = p + s['buffer'] + 4
    gen = 0xb1e3
    rng = Random(1403)
    identity = bytes(arm.uc.mem_read(arm.symbols['nes_identity_plan'] + 8, 16))
    count = 0

    def init(warm):
        arm.uc.mem_write(p, bytes(s['size']) + b'\xcd'*16)
        arm.uc.mem_write(p+s['bank_history'], bytes([warm]))

    def append(kind, slot=0, mask=0, changed=False):
        nonlocal count
        rows = bytes(16) if kind>=2 else (bytes(reversed(identity)) if changed else identity)
        tag = slot+2000 if kind<2 else 0
        used = (255 if kind==0 else 127) if kind<2 else 0
        alt = [1000+i for i in range(8)]
        rec = pack('<HHHBB16s8HBx', gen, slot, tag, kind, used, rows, *alt, mask)
        arm.uc.mem_write(q, rec)
        assert arm.call('append', [p, q])
        count += 1
        assert bytes(arm.uc.mem_read(p+s['size'],16)) == b'\xcd'*16
        if kind>=2:
            return pack('<BH', kind|128, gen)
        if not mask and not changed:
            return pack('<BHHH', 128|kind, gen, slot, tag)+(bytes([used]) if kind else b'')
        rowcode = sum(v << (3*i) for i,v in enumerate(rows))
        return (pack('<BBHHHB', kind, mask, gen, slot, tag, used) + rowcode.to_bytes(6,'little')
                + b'\x01' + b''.join(pack('<H',x) for i,x in enumerate(alt) if mask>>i&1))

    def check(records):
        expected = b''.join(records)
        assert len(expected)<=240
        assert unpack_from('<H',arm.uc.mem_read(p+s['bytes'],2))[0]==len(expected)
        assert arm.uc.mem_read(p+s['count'],1)[0]==len(records)
        assert bytes(arm.uc.mem_read(tail,len(expected)))==expected

    for m in range(256):
        warm=m%2+1
        init(warm)
        prefix=[append(2)] if (m&2) else []
        order=rng.sample(range(1,1024),8)
        bg={}
        for i,slot in enumerate(order):
            bg[slot]=append(0,slot,m if i in (0,3) else 0,i in (0,5))
            check(prefix+[bg[x] for x in sorted(bg)])
        obj=[append(1,7),append(1,2)]
        check(prefix+[bg[x] for x in sorted(bg)]+obj[::-1]+[append(3)])
    # Cold packets stay in producer order, as do records across an OBJ.
    init(0)
    check([append(2),append(0,900,5),append(0,1),append(3)])
    init(2)
    check([append(2),append(0,100),append(1,7),append(0,4),append(3)])
    # Reach 240 bytes exactly, moving the full unsent tail on each insertion.
    init(2)
    batch=[append(0,i,255) for i in range(15,8,-1)]
    batch.append(append(0,1,0,True))
    assert sum(map(len,batch))==240
    check(batch[::-1])
    return dict(records=count, masks=256, boundary=240)


if __name__=='__main__':
    root = OUT/sys.argv[1]
    result = {mode:test(root,mode) for mode in ('debug','release')}
    print(result)
    (root/'order.json').write_text(json.dumps(result,indent=2))
