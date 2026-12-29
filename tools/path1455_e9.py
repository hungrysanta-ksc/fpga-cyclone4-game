# SPDX-License-Identifier: MIT
"""Isolate a first E9 SFU rejection through the actual 1454 plan SPI endpoint."""
import binascii
from pathlib import Path
from loader_cart1102 import run

root=Path(__file__).resolve().parents[2]/'probes'
board=root/'nes-window1454/jbr/share/jbk'
out=root/'nes-window1455/path'
def crc8(data):
    c=0
    for b in data:
        c^=b
        for i in range(8):
            c=((c<<1)^7 if c&128 else c<<1)&255
    return c

def e9(start,count,corrupt=False):
    data=b''.join(bytes([0x80,7,14,i+151,0,i-1,2]) for i in range(start,start+count))
    wire=bytes([0xe9,len(data),0,count])+data+binascii.crc_hqx(data,65535).to_bytes(2,'big')
    return wire+bytes([crc8(wire)^corrupt,0xa5])

def test(arm=False):
    base=Path(__file__).with_suffix('.sv').read_text()
    vectors=[]
    def emit(start,count,sent=0,corrupt=False,linked=None):
        wire=e9(start,count,corrupt)
        if linked is not None and arm:
            actual=(out.parent/'village'/linked).read_bytes()
            assert wire==actual,linked
            print('LINKED',linked,len(actual),flush=True)
            wire=actual
        accept=1<=count<=16 and not corrupt
        m=sent+int(accept)
        expected=bytes([0,0xd7,4,1 if accept else 128,0,m])+bytes(8)+bytes([0 if accept else 4])+bytes(4)
        expected+=bytes([crc8(expected[1:])])
        if not accept:
            assert expected.hex()=='00d7048000000000000000000000040000000015'
        vectors.append(f"    check_upload({len(wire)}, {len(wire)*8}'h{wire.hex()}, 160'h{expected.hex()}, {int(accept)}, {count}, {m});")
    for count in (21,0,1,14,15,16,17,29):
        vectors.append('    restart();')
        emit(1,count,linked='e9-21.bin' if count==21 else None)
    vectors.append('    restart();')
    emit(1,15,corrupt=True)
    vectors.append('    restart();')
    emit(1,15,linked='e9-fixed-15.bin')
    emit(16,6,1,linked='e9-fixed-6.bin')
    vectors.append('    restart();')
    emit(1,16)
    emit(17,5,1)
    for more in (2,14):
        vectors.append('    restart();')
        emit(1,15)
        emit(16,more,1)
    tb=base.replace('// VECTORS','\n'.join(vectors))
    out.mkdir(exist_ok=True,parents=True)
    (out/'tb.sv').write_text(tb)
    return tb
if __name__=='__main__':
    import sys
    tb=test('--arm' in sys.argv)
    if '--prepare' not in sys.argv:
        result=run('e9',board,'path1455_e9',tb,
                   'nes_domain_reset124 nes_native_mailbox206 nes_plan_batch206 nes_plan_spi200',OUT=out)
        for s in result.splitlines():
            if '# PASS ' in s or '# E9 ' in s: print(s)
