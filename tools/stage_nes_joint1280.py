# SPDX-License-Identifier: MIT
"""Allow checked inactive DMA while the same OAM reuse head owns the queue."""
import sys,json,shutil
from stage_nes_joint1278 import build,LOADER_SOURCE,BOARD
from run_nes_joint1279 import ROOT as PREV,CLIENT as OLD

ROOT=PREV.with_name('nes-window1280')

def stage(dest):
    assert dest.name in ('held01','held02')
    b=bytearray((OLD/'body.bin').read_bytes())
    labels=json.loads((OLD/'labels.json').read_text())
    rom=bytearray.fromhex((OLD/'sink-program.hex').read_text())
    def edit(at,old,new):
        i=at-0x2000
        assert b[i:i+len(old)]==old and len(old)==len(new),hex(at)
        b[i:i+len(new)]=new
    h=bytes.fromhex
    # Move the existing eight-way omitted-column comparison to the
    # cartridge extension. Both exits return to the original WRAM code.
    loop=b[0x1777:0x17e3]
    at=loop.index(h('4c7b384c4a38'))
    assert not any(loop[at+6:]) and rom[0x1b90:]==bytes([255])*112
    # Branch offsets still point at the same two 3-byte jumps. Use
    # local JMPs to reach bank-changing exits.
    moved=loop[:at]+h('4ce89b4cec9b')
    assert len(moved)<=88
    rom[0x1b90:0x1bf0]=moved.ljust(88,b'\xea')+h('5c7b387e5c4a387e')
    labels['eight']=0x9b94
    edit(0x384e,h('4c773700'),h('5c909b00'))
    # $7e:37e1 is zero in the loaded image. Set only in the synchronous
    # op9 or section 5 service after validation. Clear on every return.
    # A pending head at idle is always served before opportunistic DMA.
    # service -> check VBlank -> prefix -> return sticky STOP status.
    handler=h('20 19 36 d0 19 ad 12 42 29 80 00 f0 11 8f e1 37 7e 20 f8 2d a9 00 00 8f e1 37 7e ad 36 12 60')
    assert len(handler)==31
    # During service, $6000 still names our unretired packet. No later packet
    # can be at the head until the CPU writes the receipt. A8 in and out.
    gate=h('af e1 37 7e 30 04 ad 00 60 60 a9 00 60')
    edit(0x3777,loop,(handler+gate).ljust(len(loop),b'\0'))
    edit(0x354d,h('201936'),h('207737'))
    for addr in (0x2f1d,0x3a37):edit(addr,h('ad0060'),h('209637'))
    labels.update(held_service=0x7e3777,head_check=0x7e3796)
    if dest.name=='held02':
        # A long section 5 repeat can itself span the remaining VBlank.
        # Permit one prefix before programming channel 0. It does not
        # touch $2181..83 or the validated remaining count at DP $60.
        # $2565 checks sticky STOP before the first WRAM transfer.
        fill=h('ad 00 12 c9 05 05 d0 03 20 77 37 a9 08 80 60')
        edit(0x37a3,bytes(len(fill)),fill)
        edit(0x2553,h('a90880'),h('20a337'))
        labels.update(fill_service=0x7e37a3)
    build(LOADER_SOURCE,dest,bytes(b),labels,compact_mvn=True,minimum=2,short_pairs=True)
    info=json.loads((dest/'build.json').read_text())
    print('free',info['physical_free_B'])
    assert info['physical_free_B']>=0
    path=dest/'sink-program.hex'
    compressed=bytes.fromhex(path.read_text())
    assert len(compressed)==5120 and rom[5056:5120]==compressed[-64:]
    path.write_text(''.join(f'{x:02x}\n' for x in compressed+rom[5120:]),newline='\n')

if __name__=='__main__':
    if sys.argv[1]=='fit':
        from time_nes_spi1277 import main
        path=ROOT/(sys.argv[2]+'-inputs')
        shutil.copytree(BOARD,path)
        shutil.copyfile(ROOT/sys.argv[3]/'sink-program.hex',path/'sink-program.hex')
        main(ROOT/sys.argv[2],path)
    else:
        ROOT.mkdir(exist_ok=True)
        stage(ROOT/sys.argv[1])
