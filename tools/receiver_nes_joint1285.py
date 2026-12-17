# SPDX-License-Identifier: MIT
"""1285. Prefer a complete inactive map page, then charge validated sparse groups."""
import json
import shutil
import sys
from unittest.mock import patch
import boot_nes_column854 as boot
from receiver_nes_joint1284 import ROOT as OLD, ARM, BASE, LOADER_SOURCE, BOARD

ROOT=OLD.with_name('nes-window1285')
SAMPLE='shortlimitdirectsample'
GATE=SAMPLE+'gatefixed2'
h=bytes.fromhex


def fixed_encoder(body,prefix,minimum,*,short_pairs):
    # Keep the 1285 control's parse so changing the dispatch does not
    # change the boot decompression schedule. Only literal tokens may
    # differ. The normal loader still replays and verifies the whole body.
    from pack_nes_column854 import encode,decode
    ref=(ROOT/SAMPLE/'body.bin').read_bytes()
    assert (prefix,minimum,short_pairs)==(0,2,True)
    stream=bytearray(encode(ref,0,2,short_pairs=True))
    i=j=0
    while i<len(stream):
        flags=stream[i]
        i+=1
        for bit in range(8):
            if i==len(stream):break
            if flags & (1<<bit):
                n=(stream[i]&15)+2
                i+=1+(n>2)
                j+=n
            else:
                stream[i]=body[j]
                i+=1
                j+=1
    assert j==len(ref) and decode(stream,0,len(body),2,short_pairs=True)==body
    return bytes(stream)


def make(name):
    assert name in ('scan01','shortlimit','shortlimitdirect',SAMPLE,SAMPLE+'cost',GATE)
    src=OLD/'bitspairtablerows'
    b=bytearray((src/'body.bin').read_bytes())
    labels=json.loads((src/'labels.json').read_text())
    rom=bytes.fromhex((src/'sink-program.hex').read_text())

    def put(at,end,s):
        raw=h(s)
        assert len(raw)<=end-at
        b[at-8192:end-8192]=raw.ljust(end-at,b'\xea')

    # Y retains the head. Walk back by one descriptor only after CPX
    # proves X>head (C=1 for SBC). Keep both original tests, 1536 bytes
    # and source $5800 in either bank. Sample the beam AFTER searching.
    assert b[0xe85:0xe9d]==h('bf04407e c90006 d00c bf00407e 29ff7f c90058 f001 bb 80c8')
    assert b[0xec9:0xed6]==b'\xea'*13
    put(0x2e8c,0x2e8e,'d0 3b')
    put(0x2ec9,0x2ed6,'ec 52 12 f0 cc 8a e9 08 00 aa 80 b0')
    if name=='scan01':
        # The only caller just wrote #2 to $1025.
        put(0x2c36,0x2c3b,'80 03')
    else:
        # 1284's unrolled CGRAM+OAM pair never uses the generic loop count.
        # Keep STOP before both, reserve five more lines on beam recheck.
        put(0x2c1a,0x2c2c,'e2 20 a9 02 8d 25 10 80 18')
        put(0x2c2f,0x2c3b,'')
        labels.pop('final_upload212_entry',None)
        put(0x2de0,0x2de1,'f2')
        put(0x2c48,0x2c4b,'c9 a0 05')
    if 'direct' in name:
        # A tile <=384 B can also hide a complete page. Keep the
        # original large-tile checks and the post-selection STOP check.
        put(0x2e16,0x2e2e,'bf 04 40 7e c9 81 01 90 5d bf 00 40 7e 29 00 70 c9 00 50 f0 51 80 01')
    if 'sample' in name:
        # All three callers enter with A16. Test $4212 before the first
        # pad service. Both timeout loops and the STOP before DMA remain.
        assert [i+8192 for i in range(len(b)) if b[i:i+2]==h('682d')]==[0x2bb8,0x2df6,0x393d]
        put(0x2d68,0x2d70,'a9 ff ff 8d 3e 10 80 0a')
    if name.endswith('cost'):
        # Control only. Reduces the reserve for ALL early groups.
        put(0x3905,0x3908,'c9 60 04')
    if name==GATE:
        # Keep the original >=241 fresh wait. Enter bank 0 with carry
        # from CMP #230. $3d00 is the end index of the accepted column.
        # Only its head may bypass the inflated page charge. The transfer
        # itself still rechecks index, source and length at $9a43.
        put(0x38fc,0x3902,'c9 e6 5c e5 9b 00')
        # Replace two local trampolines by their original long jumps.
        # Retarget all eight unequal branches, preserve $9bff fill.
        assert rom[0x1bdd:]==h('4c e8 9b 4c ec 9b')+b'\xea'*5+h('5c 7b 38 7e 5c 4a 38 7e')+b'\xff'*16
        ext=bytearray(rom[:0x1bdd])
        for off in range(0x1b9a,0x1bd3,8):
            assert ext[off]==0xd0 and off+2+ext[off+1]==0x1be0
            ext[off+1]+=1
        # Late -> single. Early non-column -> original budget test.
        # Early column -> group. C=0 on the early path, so ADC adds 8.
        rom=bytes(ext)+rom[0x1be8:0x1bf0]+h(
            'c2 20 b0 12 8a 69 08 00 cf 00 3d 7e f0 04 5c 02 39 7e 5c 27 39 7e 5c 0a 39 7e ff')
    with patch.object(boot,'encode',fixed_encoder if name==GATE else boot.encode):
        boot.build(LOADER_SOURCE,ROOT/name,bytes(b),labels,compact_mvn=True,minimum=2,short_pairs=True)
    print(name,json.loads((ROOT/name/'build.json').read_text())['physical_free_B'])
    p=ROOT/name/'sink-program.hex'
    data=bytes.fromhex(p.read_text())
    assert len(rom)==7168 and len(data)==5120 and data[5056:]==rom[5056:5120]
    p.write_text(''.join(f'{x:02x}\n' for x in data+rom[5120:]),newline='\n')

if __name__=='__main__':
    if sys.argv[1]=='fit':
        from time_nes_spi1277 import main
        path=ROOT/(sys.argv[2]+'-inputs')
        shutil.copytree(BOARD,path)
        shutil.copyfile(ROOT/sys.argv[3]/'sink-program.hex',path/'sink-program.hex')
        main(ROOT/sys.argv[2],path)
    else:
        for name in sys.argv[1:]:make(name)
