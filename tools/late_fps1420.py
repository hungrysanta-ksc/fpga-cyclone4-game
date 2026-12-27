# SPDX-License-Identifier: MIT
"""Local Contra no-input replay. Two warmups + the 57.55..58.51 s NTSC window."""
from functools import lru_cache
from unittest.mock import patch
import sys, json
import capture_fps1415 as src
from stream_fps1417 import blocks,run,decode
from verify_fps1415 import part,owners
from prepare_fps1419 import ARM,OUT as BASE
OUT=BASE.parent/'nes-window1420/late-inputs'

def collect():
    assert not (OUT/'demo.trace').exists(), 'existing NMI capture'
    # Save full NMI snapshots only under private probes. Use the same mapper and
    # controller setup as 1415, extend its span to the missing earlier 0.45 s.
    origin=src.ref.run_script
    def limited(*args,**kwargs):
        lua=OUT/'tests/nes-functional/demo.lua'
        data=lua.read_text()
        left=data.index('if ((frame>=900')
        right=data.index(' and frame~=last then',left)
        lua.write_text(data[:left]+'if frame>=3450 and frame<=3520'+data[right:])
        return origin(*args,**kwargs)
    with patch.object(src,'CAP',OUT),patch.object(src.ref,'run_script',limited):
        src.collect()
    for k in range(3480,3521):
        name=f'u{k}.trace'
        assert (src.CAP/name).read_bytes()==(OUT/name).read_bytes()

@lru_cache(None)
def ram(k):
    with patch.object(src,'CAP',OUT):return bytes(src.state('u'+str(k)))

# k is the zero-based Mesen display index. The NMI snapshot at k+1
# contains the completed image, name table, palette and OBJ evaluation.
@lru_cache(None)
def frame(k):
    from objects_fps1415 import ranked
    reference=layout()
    data=ram(k+1)
    meta=(OUT/f'u{k+1}.trace').read_bytes().split(b'\n',1)[0].split()
    assert (int(meta[7]),int(meta[8]),int(meta[15]),int(meta[16]))==(176,30,2978,928)
    nt=data[8976:11024]
    palette=[data[64+8*(i%4)+i//4] for i in range(32)]
    bg=[]
    for y in range(28):
        r=(reference[4][y*8]>>5)&31
        for c in range(33):
            base=(c//32)*1024
            attr=nt[base+960+r//4*8+(c%32)//4]
            bg.append(256+nt[base+r*32+c%32]+((attr>>((r&2)*2+(c&2))&3)<<14))
    objects=ranked(int(meta[7]),data[520:776],data[784:8976],True)
    assert objects==owners(True)[k+1]
    f=[bg,list(range(224)),objects,[],reference[4],palette,[],[]]
    if k in (3512,3514,3516):assert f==part(k,True)
    return f

@lru_cache(None)
def layout():return part(3512,True)

def late(start=3458,n=30):
    # NTSC 60.0988 Hz. Includes two preceding bank warmups. Spacing is
    # controlled, not inferred from unsynchronized hardware ACK timestamps.
    assert n>0 and start>=3454 and start+2*(n-1)<=3519
    seq=[]
    prev=None
    for k in range(start-4,start+2*n,2):
        data=ram(k+1)[784:8976]
        packets=blocks(frame(k),generation=len(seq)+1)
        if prev is not None:
            head=bytearray(packets[0])
            if data==prev:head[11]|=8
            else:
                assert {i//128 for i,(a,b) in enumerate(zip(prev,data)) if a!=b}=={63}
                head[5]=0x35
                head[10]|=3
                head[11]|=240
            packets[0]=bytes(head)
        seq.append(packets)
        prev=data
    return seq

def verify(root=ARM):
    result=[]
    for k,(tx,calls) in enumerate(run(root,late())):
        slots=decode(tx)
        obj=sum(i[0] for i in slots)
        record=dict(k=3454+2*k,tiles=len(slots),obj=obj,e8=calls.count(232),
             tile_packets=sum(q[0]==225 and q[1]==7 for q in tx),
             map_wire=sum(len(q) for q in tx if q[0]==225 and q[2]==2))
        print(record,flush=True)
        result.append(record)
    (OUT/f'arm-{root.name}.json').write_text(json.dumps(result,indent=2))
    return result

@lru_cache(None)
def mesen_palette():
    from pathlib import Path
    import re
    cpp=Path('C:/works/emucap/adapters/mesen2/work/mesen/Core/NES/NesDefaultVideoFilter.cpp')
    row=next(line for line in cpp.read_text().splitlines() if '/* 2C02 */' in line)
    rgb=[bytes.fromhex(c) for c in re.findall(r'0xFF([0-9A-Fa-f]{6})',row)]
    assert len(rgb)==64
    return rgb

def pixels(root=ARM,mode='debug',start=3458,n=30):
    """Cold linked ARM planner per frame against each captured Mesen PNG."""
    from io import BytesIO
    from PIL import Image
    from verify_fps1412 import ref,inspect
    rgb=mesen_palette()
    sizes=[]
    for k in range(start-4,start+n*2,2):
        raw=(OUT/f'u{k+1}.trace').read_bytes()
        img=Image.open(BytesIO(raw[raw.index(b'\x89PNG'):])).convert('RGB').crop((0,8,256,232))
        expected=img.tobytes()
        # Some PPU palette indices have identical RGB (e.g. $20 and $30).
        # Compare the rendered bytes after palette expansion.
        indices={v:i for i,v in enumerate(rgb)}
        indexed=bytes(indices[expected[i:i+3]] for i in range(0,len(expected),3))
        got={}
        report=ref.execute(root,mode,'contra',frame(k),CARTS={'unh':src.chip('contra')},
            GAMES={'contra':('unh',0xc50a8304)},inspect_frame=inspect({'contra':indexed},ram(k+1)[784:8976],
                explicit_alt=True,reconstructed=got))
        assert report['valid'] and len(got['contra'])==57344
        actual=b''.join(rgb[i] for i in got['contra'])
        assert actual==expected,(k,sum(a!=b for a,b in zip(actual,expected,strict=True)))
        sizes.append(len(got['contra']))
    result=dict(first=start-4,frames=len(sizes),pixels=sum(sizes),rgb_mismatches=0)
    print('PASS',mode,result)
    return result

if __name__=='__main__':
    for job in sys.argv[1:]:
        if job=='collect':collect()
        elif job=='verify':verify()
        elif job in ('debug','release'):pixels(mode=job)
        else:raise ValueError(job)
