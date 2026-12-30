# SPDX-License-Identifier: MIT
"""Port the 1456 direct-HDMA redundancy to each shipped receiver in place."""
from hashlib import sha256
from pathlib import Path
import json

from audit_cart1457 import ECO1436

PROBES=Path(__file__).resolve().parents[2]/'probes'
OUT=PROBES/'nes-window1458/receiver'
AUDIT=json.loads((PROBES/'nes-window1457/audit.json').read_bytes())['boards']
HEX='sink-program.hex'
HOOK=bytes.fromhex('a903 8d4043 a90d 8d4143 9c4243 ad1343 8d4343 a97f 8d4443 a912 8f063c7e 8d0c42 a902 6b')
ADMIT=b''.join(bytes([0xa9,v])+bytes.fromhex('8f063c7e 8d0c42 6b') for v in (0,2,14))


def digest(data):
    return sha256(data).hexdigest()


def read(path):
    return bytes.fromhex((path/HEX).read_text())


def prior(name,mode='release'):
    assert mode in ('debug','release')
    board=AUDIT[name]
    base=read(PROBES/board.get(mode,board['release'])['fit']/'inputs')
    if name not in ECO1436:
        return base,base
    eco=PROBES/'nes-window1436'/name
    check=json.loads((eco/'checked.json').read_bytes())
    actual=read(eco/'client')
    assert digest(actual)==check['receiver'] and digest(base)==check['previous_rom']
    return base,actual


def program(name,mode='release',raw=False):
    _,source=prior(name,mode)
    assert len(source)==7168 and source.find(bytes.fromhex('af063c7e8d0c42')) in (0x185a,0x1883)
    if name=='lag':
        assert source[0x142a:0x142d]==bytes.fromhex('4cc49b') and source[0x1bc4:0x1be8]==HOOK
        if not raw:
            return source
        # Remove the exact 1456-only jump and hook before extending it.
        base=prior('191')[1]
        assert source[:0x142a]==base[:0x142a] and source[0x142d:0x1bc4]==base[0x142d:0x1bc4]
        assert source[0x1be8:]==base[0x1be8:]
        source=base
    assert source[0x1420:0x143e]==ADMIT and source[0x1491:0x1494]==bytes.fromhex('8d0c42')
    assert not any(bytes([n,0x43]) in source[0x1400:] for n in range(0x40,0x50))
    result=bytearray(source)
    if name=='m4b':
        # This client already uses $9BC4 for a column compare. $9A0D
        # is the last unused region before its dispatch. Normal uses
        # A8/X16. HDMA is off, so copying CH1's five setup registers
        # cannot race a line load. Preserve X, the entry stack and A.
        # $9420 still writes zero via the unchanged raw mask helper's
        # final two stores. $942A returns A=2 as before. Keep $9BFF.
        assert digest(source)=='e1b5af0172fb6abfceea17a3b26639243ad9d8b711ac3ade94b5975c75d590a7'
        assert source[0x1a0d:0x1a20]==b'\xff'*19 and source[-1]==255
        result[0x1420:0x1434]=bytes.fromhex('a900 8012 8f063c7e 8003 4c0d9a 8d0c42 a902 6b ea')
        result[0x1a0d:0x1a20]=bytes.fromhex('da a20400 bd1043 9d4043 ca 10f7 fa a912 4c2494')
        if raw:
            # Retain the 3 public entry points. Save the selected mask
            # across the five-register copy, then enter the common STA
            # path at $9424. The zero mask enters directly at $9420.
            result[0x1420:0x143e]=bytes.fromhex(
                'a900 8000 8f063c7e 8005 a912 4c0d9a 8d0c42 8005 a91e 4c0d9a 290e 6b ea ea')
            result[0x1a0d:0x1a20]=bytes.fromhex('48 da a20400 bd1043 9d4043 ca 10f7 fa 68 4c2494')
        assert len(result)==len(source)
        return bytes(result)
    assert set(result[0x1bc4:])=={255},name
    result[0x142a:0x142d]=bytes.fromhex('4cc49b')
    code=HOOK
    if raw:
        # $3184 already chooses these two paths from the low byte
        # of the raw line count at $1240. Re-read the same frozen
        # metadata before HDMAEN. CH2/CH3 keep their existing mode
        # and layer table pointers and channel order. A at return
        # equals the original mask, no stack or flag spill.
        result[0x1434:0x1437]=bytes.fromhex('4cc49b')
        code=HOOK[:24]+bytes.fromhex('ad4012 f004 a91e 8002 a912 8f063c7e 8d0c42 290e 6b')
    assert code[:24]==HOOK[:24] and len(code)<=59
    result[0x1bc4:0x1bc4+len(code)]=code
    return bytes(result)


def apply(tree,name,mode='release',raw=False):
    tree=Path(tree)
    data=program(name,mode,raw)
    assert read(tree) in (*prior(name,mode),program(name,mode),data),name
    (tree/HEX).write_bytes(b''.join(b'%02x\n'%v for v in data))
    assert read(tree)==data
    return digest(data)
