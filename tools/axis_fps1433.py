# SPDX-License-Identifier: MIT
"""Force coarse horizontal motion across X=63/0 on every active linked profile."""
from concurrent.futures import ProcessPoolExecutor
from struct import unpack_from
import json
from prepare_fps1433 import ARM, OUT, MODES, ACTIVE
from package_fps1427 import FIRMWARE, sha
from ring_fps1430 import Trial, layout, start, video, sample, words, R


DELTAS=(0,0,1,1,1,0,0,0)


def frames():
    src, pattern, _=sample(0)
    assert src[1]==list(range(224)) and not src[3]
    out=[]
    for dx in DELTAS:
        p=src[:]
        p[2]=[]  # Exercise the BG-only, aligned, previously left-justified case.
        x=(63+dx)&63
        p[0]=[src[0][33*j+(i+dx)%32] for j in range(28) for i in range(33)]
        p[4]=[(w & ~(0x41f | (31<<15) | (7<<30))) | (x&31) | ((x&32)<<5) for w in src[4]]
        out.append(p)
    return out,pattern


def verify(data,bank,hdma,pattern):
    tiles,page=bank
    pos=y=0
    while hdma[pos]:
        count,h,v=unpack_from('<BHH',hdma,pos)
        assert 0<count<=127 and h%8==0
        pos+=5
        for line in range(y,y+count):
            row=(line+v+1)&255
            assert row%8==line%8
            if line%8:continue
            for col in range(32):
                x=(h//8+col)%64
                offset=2048*(x//32)+64*(row//8)+2*(x%32)
                w=unpack_from('<H',page,offset)[0]
                source=data[0][33*(line//8)+col]
                addr=(source&16383)*16
                assert (w&0xfc00)==0x2000|((source>>14)<<10)
                assert tiles[0,w&1023]==pattern[addr:addr+16]
        y+=count
    assert y==224 and not any(hdma[pos:])


def test(job):
    mode,ids=job
    m=Trial(ARM,mode,layout(ARM,mode))
    rr=m.layout['nes_resident211']
    shifts,pattern=frames()
    result={}
    for board in ids:
        start(m,board,shifts)
        banks=[({},bytearray(4096)) for _ in range(2)]
        oam,cgram=bytearray([255])*544,bytearray([255])*512
        wire=[]
        for i,p in enumerate(shifts):
            first=len(m.trace)
            assert m.play_frame(i+1)
            assert words(m,R+rr['active'],1)==i%2
            tx=m.trace[first:]
            bank=banks[i%2]
            hdma=video.upload(tx,bank,oam,cgram,pattern)
            verify(p,bank,hdma,pattern)
            wire.append(sum(len(q) for q in tx if q[0]==225 and q[2]==2))
        assert not wire[4] and not wire[7] and m.calls.count(0xea)==len(shifts)
        result[f'{board:02x}']=wire
    return result


def main():
    jobs=[(mode,ACTIVE[i:i+6]) for mode in MODES for i in range(0,len(ACTIVE),6)]
    tables={mode:{} for mode in MODES}
    with ProcessPoolExecutor(4) as pool:
        for (mode,_),rows in zip(jobs,pool.map(test,jobs),strict=True):
            tables[mode].update(rows)
    assert tables['debug']==tables['release'] and len(tables['debug'])==len(ACTIVE)
    report=dict(wire=tables['debug'],columns=[(63+x)%64 for x in DELTAS],
                same_debug_release=True,firmware={m:sha((ARM/m/FIRMWARE).read_bytes()) for m in MODES})
    (OUT/'axis.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
