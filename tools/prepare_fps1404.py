# SPDX-License-Identifier: MIT
"""Place the one-shot NTSC rendezvous outside the compressed consumer."""
from prepare_fps1403 import OUT as PREV, BASE,LAST,RTL as PRIOR,REPO,TREE,NAME,edit,sys,shutil
OUT=PREV.parent/'nes-window1404'
PREVIOUS=PREV/'fast'
RTL=OUT/'fit01'

def program(binary, ticks=3300,guard=550,skew=0):
    # A8, X16, DBR=00, stack already established. Force blank, NMI and
    # HDMA off before this call. Leave the payload and verification intact.
    rom=bytearray(binary)
    assert rom[0x1c:0x21]==bytes.fromhex('a9 01 8d 00 70')
    assert rom[0x1a10:]==b'\xff'*(len(rom)-0x1a10)
    rom[0x1c:0x21]=bytes.fromhex('20 10 9a ea ea')
    code=bytearray.fromhex('a9 01 8d 00 70')
    def wait(n):
        # Test-only reset offsets use this same loop before synchronizing.
        if n:
            code.extend(b'\xa2'+n.to_bytes(2,'little')+bytes.fromhex('ca d0 fd'))
    wait(skew)
    # First see active video, then wait for a full blank and the following
    # active edge. Each wait has an independent 65535 iteration watchdog.
    for edge in (0x10,0x30,0x10):
        code.extend(bytes.fromhex('a2 ff ff ad 12 42'))
        code.extend(bytes([edge,6]))
        code.extend(bytes.fromhex('ca d0 f8 4c dc 80'))
    wait(ticks)
    code.extend(bytes.fromhex('a9 41 8d 00 70'))
    wait(guard)
    code.extend(bytes.fromhex('a9 01 60'))
    assert len(code)<=0x1f0
    rom[0x1a10:0x1a10+len(code)]=code
    return bytes(rom)

def prepare(dst):
    src=PRIOR/TREE
    shutil.copytree(src,dst/TREE)
    f=dst/TREE/'sink-program.hex'
    binary=program(bytes.fromhex(f.read_text()))
    f.write_bytes((binary.hex('\n')+'\n').encode())
    assert bytes.fromhex(f.read_text())==binary
if __name__=='__main__':prepare(RTL)
