# SPDX-License-Identifier: MIT
"""Construct the two no-OBJ scene transitions from actual nametables."""
from functools import lru_cache
from prepare_fps1417 import BASE,OUT,RTL,ARM,TREE
from capture_fps1417 import state,CAP
from plan_cart1106 import fields,blocks
from verify_fps1416 import stream as old_stream
from verify_fps1371 import layout,decode
from wire_galaga1304 import Trial
from collections import Counter

def profile(name):return BASE if name=='credit' else OUT/name

def pins(k):return fields('u'+str(k),OUT=OUT,edition=1415)

@lru_cache(None)
def frame(k):
    model=2990 if k>2000 else 668
    template=pins(model)
    ram=state('u'+str(k+1))
    nt=ram[8976:11024]
    assert not any(v<232 for v in ram[520:776:4])
    palette=[ram[64+8*(i%4)+i//4] for i in range(32)]
    data=[]
    for y in range(28):
        r=(template[4][y*8]>>5)&31
        for c in range(33):
            base=(c//32)*1024
            attr=nt[base+960+r//4*8+(c%32)//4]
            data.append(256+nt[base+r*32+c%32]+((attr>>((r&2)*2+(c&2))&3)<<14))
    return [data,list(range(224)),[],[],template[4],palette,[],[]]

def series(start=2988,stride=4,n=7):
    seq=old_stream('closed')[:2]
    prev=None
    for k in range(start,start+stride*n,stride):
        mem=state('u'+str(k+1))[784:8976]
        f=blocks(frame(k),generation=len(seq)+1)
        if mem==prev:
            b=bytearray(f[0]);b[11]|=8;f[0]=bytes(b)
        prev=mem
        seq.append(f)
    return seq

def run(root,seq,delay=2,mode='debug'):
    m=Trial(root,mode,layout(root,mode))
    m.restart(seq)
    m.uc.mem_write(m.symbols['nes_board_id'],bytes([164]))
    m.peer.delay=delay
    for i in range(1,len(seq)+1):
        j,c=len(m.trace),len(m.calls)
        assert m.play_frame(i) and m.peer.retired==m.peer.sent
        yield m.trace[j:],m.calls[c:]

def stats(tx,calls):
    slots=decode(tx)
    out=[q for q in tx if q[0]==225]
    first=next(i for i,q in enumerate(tx) if q[0]==233)
    return dict(before_e9=sum(map(len,tx[:first])),through_e9=sum(map(len,tx[:first+1])),tiles=len(slots),groups=[q[3] for q in tx if q[0]==233],e0=calls.count(224),e8=calls.count(232),
                wire=sum(map(len,tx)),packets=len(out),bulk=sum(q[1]==7 for q in out),
                map_bytes=sum(len(q)-19 for q in out if q[2]==2),
                sections=dict(Counter(q[2] for q in out)))
