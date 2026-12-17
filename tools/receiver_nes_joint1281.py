# SPDX-License-Identifier: MIT
"""Consider a completed page-start descriptor behind a short head before clipping the transfer."""
import sys,json,shutil
from stage_nes_joint1280 import build,LOADER_SOURCE,BOARD
from stage_nes_joint1281 import BASE,ROOT

def make(dest):
    assert dest.name in ('page01','page02')
    source=BASE/'held02'
    labels=json.loads((source/'labels.json').read_text())
    b=bytearray((source/'body.bin').read_bytes())
    h=bytes.fromhex
    assert b[0xe20:0xe22]==h('f043') and b[0xe7c:0xe9d]==bytes([234])*33
    # Only check an already registered second descriptor. Preserve X if
    # absent or not a right page. Existing whole_map680 handles index swaps.
    code=h('da 8a 18 69 08 00 aa ec 50 12 b0 0f bf 00 40 7e 29 ff 7f c9 00 58 d0 03 68 80 ce fa 80 cb')
    assert 0x2e7c+27-50==0x2e65 and 0x2e7c+30-53==0x2e65
    if dest.name=='page02':
        # Select only a 1536-byte registered map tail. Existing map
        # beam validation can shorten or defer, keeping head priority
        # when a new packet arrives. Nonempty was checked at $2e11.
        # Save the head index in Y. The common length code overwrites Y.
        code=h('9b ad 50 12 38 e9 08 00 aa bf 04 40 7e c9 00 06 d0 0c bf 00 40 7e 29 ff 7f c9 00 58 f0 01 bb 80 c8')
        assert 0x2e7c+len(code)-56==0x2e65
    b[0xe21]=0x5a
    b[0xe7c:0xe7c+len(code)]=code
    build(LOADER_SOURCE,dest,bytes(b),labels,compact_mvn=True,minimum=2,short_pairs=True)
    print(json.loads((dest/'build.json').read_text())['physical_free_B'])
    p=dest/'sink-program.hex'
    rom=bytes.fromhex((source/p.name).read_text())
    data=bytes.fromhex(p.read_text())
    assert len(data)==5120 and data[5056:]==rom[5056:5120]
    p.write_text(''.join(f'{x:02x}\n' for x in data+rom[5120:]),newline='\n')

if __name__=='__main__':
    if sys.argv[1]=='fit':
        from time_nes_spi1277 import main
        path=ROOT/(sys.argv[2]+'-inputs')
        shutil.copytree(BOARD,path)
        shutil.copyfile(ROOT/sys.argv[3]/'sink-program.hex',path/'sink-program.hex')
        main(ROOT/sys.argv[2],path)
    else:make(ROOT/sys.argv[1])
