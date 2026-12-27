# SPDX-License-Identifier: MIT
"""No-input Contra maps from private Mesen snapshots at the two 1421 cuts.

Mesen and hardware clocks are independent. Sample times and histories produce
the observed row counts but are not claimed as a frame-by-frame board trace.
"""
from functools import lru_cache
from unittest.mock import patch
from prepare_fps1421 import ARM,OUT as BASE
import capture_fps1417 as src
from stream_fps1417 import blocks,run,stats
from objects_fps1415 import ranked
OUT=BASE.parent/'nes-window1422/mid-inputs'

def collect():
    assert not (OUT/'demo.trace').exists(), 'existing snapshots'
    origin=src.ref.run_script
    def limited(*args,**kwargs):
        path=OUT/'tests/nes-functional/demo.lua'
        code=path.read_text()
        a,b=code.index('if ((frame>=635'),code.index(' and frame~=last then')
        path.write_text(code[:a]+'if frame>=2310 and frame<=2420'+code[b:])
        kwargs['BLANK_NMI']='true'
        return origin(*args,**kwargs)
    with patch.object(src,'CAP',OUT),patch.object(src.ref,'run_script',limited):
        src.collect()
    for k in range(2310,2341):
        ref=src.CAP/f'u{k}.trace'
        if ref.exists():assert ref.read_bytes()==(OUT/ref.name).read_bytes()

@lru_cache(None)
def ram(n):
    if n<2000:return bytes(src.state(f'u{n}'))
    with patch.object(src,'CAP',OUT):return bytes(src.state(f'u{n}'))

@lru_cache(None)
def frame(k):
    assert 2332<=k<=2370
    meta=(OUT/f'u{k+1}.trace').read_bytes().split(b'\n',1)[0].split()
    ctrl,mask,v,t=(int(meta[i]) for i in (7,8,15,16))
    assert (ctrl,mask,v-t)==(177,30,2050)
    mem=ram(k+1)
    palette=[mem[64+8*(i%4)+i//4] for i in range(32)]
    nt=mem[8976:11024]
    x=(t&31)+(32 if t&1024 else 0)
    # The PPU coarse address increments at 2335 and every eight frames.
    # Check this phase against the visible scroll as the first tiles emerge.
    assert t==1025+(k-2335)//8
    fine=(k-2335)%8
    raster=[]
    for y in range(224):
        raster.append((0x1ec<<32)|(fine<<30)|(t<<15)|((y%8)<<12)|((y//8+1)<<5)|(t+2))
    bg=[]
    for y in range(28):
        row=y+1
        for col in range(x,x+33):
            base,c=(col//32%2)*1024,col%32
            attr=nt[base+960+row//4*8+c//4]>>((row&2)*2+(c&2))&3
            bg.append(256+nt[base+row*32+c]+(attr<<14))
    objects=ranked(ctrl,mem[520:776],mem[784:8976],True)
    return [bg,list(range(224)),objects,[],raster,palette,[],[]]


def hold(generation):
    # No visible PPU on forced blank. Feed the canonical 1411 backdrop.
    return blocks([[0]*33,[0]*224,[],[],[0]*224,[15]*32,[],[]],generation=generation)

def append(seq,f,same=False):
    packet=blocks(f,generation=len(seq)+1)
    if same:
        h=bytearray(packet[0]);h[11]|=8;packet[0]=bytes(h)
    seq.append(packet)

def mid(start=2332):
    """Initialize both target banks from real left and right map histories."""
    from capture_fps1421 import frame as active
    from verify_fps1415 import part
    import capture_fps1415 as play
    assert start in (2332,2333)
    seq=[]
    # Frame 1204 primes the far half-page, untouched at 2318 and 2320.
    assert play.state("u1205")[784:8976]==ram(2319)[784:8976]
    append(seq,part(1204,True))
    append(seq,active(2318))
    assert ram(2319)[784:8976]==ram(2321)[784:8976]
    append(seq,active(2320),True)
    seq+=[hold(4),hold(5)]
    for k in range(start,start+6,2):
        assert ram(k+1)[784:8976]==ram(start+1)[784:8976]
        append(seq,frame(k),k!=start)
    return seq

def entry():
    """Warm both banks before the measured 27-row wipes on frames 670 and 674."""
    from stream_fps1417 import frame as opening
    seq=[]
    for k in (666,667,670,674):
        assert ram(k+1)[784:8976]==ram(667)[784:8976]
        append(seq,opening(k),k!=666)
    return seq

def map_rows(tx):
    expanded=0
    for q in tx:
        if q[0]==225 and q[2]==2:
            assert q[1] in (2,4,5)
            expanded+=len(q)-19 if q[1]==2 else int.from_bytes(q[15:17],'little')
    assert expanded%64==0
    return expanded//64

def verify():
    for name,seq,expected in [('pair',entry(),[64,64,27,27]),
                              ('wide',mid(),[64,64,56,0,0,54,54,27])]:
        records=[]
        for tx,calls in run(ARM,seq):
            s=stats(tx,calls)
            records.append((map_rows(tx),s['map_bytes'],s['tiles']))
        assert [r[0] for r in records]==expected,records
        print('PASS 1421 rows, map wire payload and tile slots',name,records)

if __name__=='__main__':
    import sys
    if sys.argv[1:]==['collect']:collect()
    verify()
