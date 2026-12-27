# SPDX-License-Identifier: MIT
"""Compare source pixels, real ARM SPI commands and the actual 65816 separately."""
from functools import lru_cache
from concurrent.futures import ProcessPoolExecutor
import json,sys
from prepare_fps1415 import ARM,OUT,BOARD,BASE,TREE,RTL
from capture_fps1415 import state,chip,CAP
from objects_fps1415 import snapshots,sets,estimate
from verify_fps1412 import ref,inspect
from verify_fps1371 import layout,decode
from plan_cart1106 import fields,blocks
from wire_galaga1304 import Trial
from consumer_fps1371 import instrument
from consumer_galaga1310 import run
from PIL import Image
from io import BytesIO

SCENES={'walk':(1200,1202,1204),'wrap':(1202,1202,1204),'late':(3512,3514,3516)}
owners=lru_cache(None)(snapshots)

def part(k,current):
    f=fields('u'+str(k),OUT=OUT,edition=1415)
    assert f[2]==owners(False)[k+1]
    if current:f[2]=owners(True)[k+1]
    return f

def stream(scene,current):
    result=[]
    for i,k in enumerate(SCENES[scene],1):
        f=part(k,current)
        if scene=='wrap' and i==3:
            # Directed fine-X=0 variant. No claim this is the recorded pixel phase.
            f[4]=[v&~(7<<30) for v in f[4]]
        frame=blocks(f,generation=i)
        if i>1:
            h=bytearray(frame[0])
            a,b=[state('u'+str(n))[784:8976] for n in (k-2,k)]
            if a==b:h[11]|=8
            else:
                assert {idx//128 for idx,(x,y) in enumerate(zip(a,b)) if x!=y}=={63}
                h[5]=0x35
                h[10]|=3
                h[11]|=240
            frame[0]=bytes(h)
        result.append(frame)
    return result

def arm(root,mode,seq,delay,fault=None):
    peer=Trial(root,mode,layout(root,mode))
    def start():
        peer.restart(seq)
        peer.uc.mem_write(peer.symbols['nes_board_id'],b'\xa4')
        peer.peer.delay=delay
    start()
    for i in range(1,4):
        j,c=len(peer.trace),len(peer.calls)
        if i==3 and fault:
            peer.cut=fault
            assert not peer.play_frame(3)
            assert 234 not in peer.calls[c:]
            cold=peer.trace[:j]
            start()
            for n in (1,2):assert peer.play_frame(n)
            assert peer.trace==cold
            return True
        assert peer.play_frame(i) and peer.peer.sent==peer.peer.retired
    tx=peer.trace[j:]
    slots=decode(tx)
    jobs=sum(k[0] for k in slots)
    assert peer.peer.max_used<=4
    return dict(bg=len(slots)-jobs,obj=jobs,tile_bytes=16*(len(slots)+jobs),
                e0=peer.calls[c:].count(224),e8=peer.calls[c:].count(232),
                packets=sum(q[0]==225 for q in tx),
                map_bytes=sum(len(q)-19 for q in tx if q[0]==225 and q[2]==2),
                tx_bytes=sum(map(len,tx)),prefetched=peer.ahead)

def cpu(job):
    scene,current,delay=job
    label=f'{scene}-{1414+current}-{delay}'
    folder=OUT/'cpu'/label
    root=ARM if current else BASE
    sink=BOARD/TREE/'sink-program.hex'
    assert sink.read_bytes()==(RTL/TREE/'sink-program.hex').read_bytes()
    stats=run(root,'debug',stream(scene,current),layout(root,'debug'),folder,delay,
              board=164,sink=sink,instrument=instrument)
    start,stop=stats[1]['final'],stats[2]['final']
    rows=[l.split() for l in (folder/'events').read_text().splitlines()]
    seal=next(int(q[1]) for q in rows if q[0]=='head' and q[4]=='3' and q[-1]=='3')
    dma=[list(map(int,q[1:])) for q in rows if q[0]=='dma']
    assert all(start<=t<stop and b>0 for t,_,_,b in dma)
    return label,dict(ack_ms=round((stop-start)/21477.27,4),interval=round((stop-start)/357366),
                      line=stats[2]['line'],residual=sum(b for t,_,_,b in dma if t>=seal),
                      seal_ms=round((stop-seal)/21477.27,4),tile_clocks=stats[2]['clocks']['tile'])

def picture(k,live):
    name='u'+str(k)
    source=BOARD if live else OUT
    f=fields(name,OUT=source,edition=1415) if live else part(k,True)
    assert f[2]==owners(True)[k+1],(k,len(f[2]),len(owners(True)[k+1]))
    pixels=bytes(int(v,16) for _,_,y,x,v in map(bytes.split,(source/(name+'-pins.txt')).read_bytes().splitlines())
                 if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    data=(CAP/f'u{k+1}.trace').read_bytes()
    image=Image.open(BytesIO(data[data.index(b'\x89PNG'):])).convert('RGB').crop((0,8,256,232))
    rgb=image.tobytes()
    mapping=set(zip(pixels,zip(rgb[::3],rgb[1::3],rgb[2::3])))
    assert len(mapping)==len(set(pixels)),(k,len(mapping),len(set(pixels)))
    for mode in ('debug','release'):
        result=ref.execute(ARM,mode,'contra',f,CARTS={'unh':chip('contra')},GAMES={'contra':('unh',0xc50a8304)},
            inspect_frame=inspect({'contra':pixels},bytes(state(name)[784:8976]),explicit_alt=True))
        assert result['valid'] and result['reconstructed_pixels']==57344 and not result['reconstructed_mismatches'],(k,result)
    print('PASS pixels',live,k,len(f[2]),flush=True)
    return dict(live=live,pixels=57344,old_objects=len(owners(False)[k+1]),new_objects=len(f[2]))

def suite(key):
    if key in SCENES:
        return key,{f'{1414+i}-{m}-{d}':arm(ARM if i else BASE,m,stream(key,i),d)
                    for i in (0,1) for m in ('debug','release') for d in (2,8)}
    if key=='ablation':
        return key,{f'{scene}-{name}-{delay}':arm(root,'debug',stream(scene,True),delay)
                    for scene in ('walk','late','wrap') for delay in (2,8)
                    for name,root in (('primary',BASE),('ring',OUT/'ring'),('flow',OUT/'flow'))}
    if key=='guards':
        return key,{f'{mode}-{fault}':arm(ARM,mode,stream('walk',True),4,fault)
                    for mode in ('debug','release') for fault in ('identity','stop')}
    if key in ('early','last','primary'):
        return key,{str(k):picture(k,key=='primary') for k in
                     ((3517,1204) if key=='primary' else SCENES['walk' if key=='early' else 'late'])}
    assert key=='counts'
    report={}
    for current in (False,True):
        d=owners(current)
        for a,b in [(900,1500),(3450,3580)]:
            seq=[d[i] for i in range(a,b)]
            sizes=list(map(len,seq))
            report[f'{1414+current}-{a}']=dict(frames=b-a,peak=max(sizes),total=sum(sizes),
              overflow=[i+a for i,x in enumerate(sizes) if x>128],
              estimated_obj_writes={f'stride{hop}':sum(estimate([sets(v) for v in seq[j::hop] if len(v)<=128],4 if current else 0)
                  for j in range(hop)) for hop in (2,3)})
    return key,report

if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool:
        keys=sys.argv[1:]
        if keys and keys[0]=='cpu':
            work=[(scene,i,d) for scene in (keys[1:] or SCENES) for i in (0,1) for d in (5000,9000,13000,17000,21000)]
            tasks=pool.map(cpu,work)
        else:
            tasks=pool.map(suite,keys or [*SCENES,'counts','guards','early','last','primary','ablation'])
        for key,result in tasks:
            (OUT/('measurement-'+key+'.json')).write_text(json.dumps(result,indent=2))
            print('PASS',key,flush=True)
