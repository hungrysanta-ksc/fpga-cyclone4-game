# SPDX-License-Identifier: MIT
"""Compare coverage and inactive map admission on the same linked 1283 host."""
import sys, json, shutil
from stage_nes_joint1280 import build, LOADER_SOURCE, BOARD
from stage_nes_joint1281 import ROOT as BASE
from stage_nes_joint1283 import ROOT as ARM

ROOT=ARM.with_name('nes-window1284')
h=bytes.fromhex

def make(name):
    src=BASE/'page02'
    b=bytearray((src/'body.bin').read_bytes())
    labels=json.loads((src/'labels.json').read_text())
    def put(at,end,s):
        raw=h(s)
        assert len(raw)<=end-at
        b[at-8192:end-8192]=raw.ljust(end-at,b'\xea')
    if 'bits' in name:
        # At bit 7 rollover the current unit has just been merged. The
        # original scalar tail handles partial bytes and unaligned starts.
        assert b[0x8be:0x8c2]==h('266ee8c8') and b[0x85b:0x85e]==h('4c713a')
        put(0x285b,0x285e,'a9 00 04')
        put(0x28be,0x28c2,'4c 71 3a')
        # A8, carry=1, X coverage index, Y history index. Previous unit
        # still counted. Check each full byte for overlap before updating.
        put(0x3a71,0x3ab4,'''
          26 6e e8 c8 c2 20 c6 6c f0 21
          a5 6c 38 e9 08 00 90 1c 85 6c
          e2 20 bd 80 12 d0 16 a9 ff 9d 80 12 99 20 13
          e8 c8 c2 20 a5 6c d0 df
          4c c8 28 4c a3 28 4c 02 29''')
        labels={k:v for k,v in labels.items() if not k.endswith('941')}
        labels['aligned1284']=0x7e3a71
    if 'page' in name:
        # Probe the penultimate descriptor when the tail is not a right page.
        put(0x2e7c,0x2e9d,'''
          9b ad 50 12 38 e9 08 00 aa bf 00 40 7e 29 ff 7f c9 00 58
          f0 0a ec 52 12 f0 04 4c b2 37 ea bb 80 c8''')
        put(0x37b2,0x37e1,'8a 38 e9 08 00 aa bf 00 40 7e 29 ff 7f c9 00 58 f0 01 bb 4c 65 2e')
    if 'owned' in name:
        # No more payload reads. Channel zero and the WRAM latch are
        # released, but op2 still owns the FIFO until its checked ACK.
        assert b[0x64b:0x64e]==h('4c5a27')
        put(0x264b,0x264e,'4c b2 37')
        put(0x37b2,0x37e1,'''
          ad 00 12 29 ff 00 c9 02 00 d0 05 20 77 37 d0 03 4c 5a 27 4c aa 27''')
    if 'tail' in name:
        # Check the last three descriptors only. Do not break up a page
        # being built. The existing retirement path swaps an interior slot.
        put(0x2e7c,0x2e9d,'''
          a0 03 00 ad 50 12 38 e9 08 00 aa bf 00 40 7e 29 ff 7f c9 00 58
          f0 36 ec 52 12 f0 cd 88 d0 31 80 32''')
        put(0x2ec9,0x2ed3,'4c cc 37 8a 80 b3 4c d5 37')
        put(0x37cc,0x37e1,'bf 04 40 7e c9 00 06 f0 03 ae 52 12 4c 65 2e')
    if 'table' in name:
        put(0x264b,0x264e,'4c b2 37')
        put(0x37b2,0x37cc,'ad 00 12 c9 02 05 d0 05 20 77 37 d0 03 4c 5a 27 4c aa 27')
    if 'pair' in name:
        # upload165 constructs exactly two final entries at $1100 and
        # $1108. Keep both source addresses and both validated lengths.
        # The STOP, VBlank, HDMA and publication routines stay in place.
        assert b[0xc57:0xc5e]==h('22 20 94 00 ea c2 20')
        put(0x2c5e,0x2ce4,'''
          a9 02 22 8d 00 43 ad 00 11 8d 02 43 ad 04 11 8d 05 43
          e2 20 a9 7f 8d 04 43 9c 21 21 a9 01 8d 0b 42
          c2 20 9c 02 21 a9 00 04 8d 00 43 ad 08 11 8d 02 43
          ad 0c 11 8d 05 43 e2 20 a9 01 8d 0b 42 80 45''')
        labels={k:v for k,v in labels.items() if not 0x2c5e<=v&65535<0x2ce4}
    if 'fence' in name or 'bound' in name:
        # The charge is only a scheduling hint. Sample the beam before
        # active palette/OAM changes; reserve more for the full OAM pair.
        assert 'pair' in name
        if 'fence' in name:
            put(0x2c45,0x2c4d,'80 06')
        else:
            put(0x2c48,0x2c4b,'c9 00 0b')
        put(0x2ddf,0x2de3,'4c a0 2c')
        put(0x2ca0,0x2ce4,'''
          2c d8 14 f0 04 c9 f2 80 02 c9 ec b0 03 4c e3 2d 4c f3 2d''')
    if 'rows' in name:
        # Warm two-row raw table, reusable entries 0 and 2. Entries
        # 1,3,4,5 are still transferred in order, with STOP at each.
        assert 'pair' in name and 'bound' not in name and 'fence' not in name
        assert b[0x11de:0x11e8]==h('a4 78 c0 15 00 90 03 4c da 32')
        put(0x31e3,0x31e5,'ea ea')
        put(0x32e1,0x32e4,'4c a0 2c')
        put(0x2ca0,0x2cb9,'''
          c0 05 00 d0 11 ae 40 12 e0 02 00 d0 09 ae 5c 12 ca d0 03
          4c e4 32 4c e8 31''')
        put(0x3348,0x334b,'20 b9 2c')
        put(0x2cb9,0x2ce4,'''
          c0 05 00 d0 22 20 19 36 d0 20
          ad 20 10 09 61 6a 8d 02 43 a5 76 09 10 00 8d 16 21
          8e 05 43 e2 20 a9 01 8d 0b 42 c2 20 4c 19 36 60''')
    if 'beam' in name:
        # Only the two direct uploads remain. The previous descriptor
        # count was private to the removed loop. Enter the existing STOP
        # check and always re-latch the beam before selecting the pair.
        assert 'pair' in name and b[0xc3b:0xc40]==h('c2 20 20 19 36')
        put(0x2c1a,0x2c2c,'e2 20 a9 02 8d 25 10 80 18')
        put(0x2c2f,0x2c3b,'')
        put(0x2c45,0x2c4d,'80 06')
        put(0x2ddf,0x2de3,'4c f6 2b')
        put(0x2bf6,0x2c09,'2c d8 14 f0 04 c9 f3 80 02 c9 ed b0 03 4c e3 2d 4c f3 2d')
    if 'behind' in name:
        # One short tile can hide an entire accepted page. Retain the
        # first (tail) test, and look exactly one record further back.
        assert 'pair' in name and not any(w in name for w in ('beam','page','tail'))
        assert b[0xe8c:0xe8e]==h('d0 0c')
        put(0x2e8c,0x2e8e,'d0 3b')
        put(0x2ec9,0x2ed3,'ec 52 12 f0 97 4c f6 2b')
        put(0x2bf6,0x2c09,'8a 38 e9 08 00 aa 4c 8e 2e')
        put(0x2c1a,0x2c2c,'e2 20 a9 02 8d 25 10 80 18')
        put(0x2c2f,0x2c3b,'')
    if 'fill' in name:
        # Recheck after a long repeat that can span VBlank start.
        assert 'table' in name and b[0x140d:0x1410]==h('4c 5a 27')
        put(0x340d,0x3410,'4c b2 37')
        put(0x37b2,0x37cc,'ad 00 12 c9 02 05 f0 05 c9 05 05 d0 05 20 77 37 d0 03 4c 5a 27 4c aa 27')
    build(LOADER_SOURCE,ROOT/name,bytes(b),labels,compact_mvn=True,minimum=2,short_pairs=True)
    print(name,json.loads((ROOT/name/'build.json').read_text())['physical_free_B'])
    p=ROOT/name/'sink-program.hex'
    rom=bytes.fromhex((src/p.name).read_text())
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
    else:
        for name in sys.argv[1:]:make(name)
