# SPDX-License-Identifier: MIT
"""Feed the 1448 LAG receiver with linked ARM traffic in Mesen.

The two idle banks warm first. Vary the input/CPU delay before BEGIN instead
of presenting model values as hardware FPS. The peer schedules credits per
transaction; the consumer sees the four-credit limit and prior bulk receipt.
"""
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch
import json,sys
from pathlib import Path
from hashlib import sha256
import replay_fps1423 as timed
import test_lag1449 as bench
from prepare_cart1449 import OUT,BASE,PRIOR
from prepare_lag1447 import DEST
from zipfile import ZipFile

def stream(scene):
    frames=list(dict(ladder=bench.ladder, mixed=bench.mixed, directed=bench.directed, reentry=bench.reentry)[scene.removesuffix('_q9')]())
    blocks=[]
    for n,((parts,_,_),dirty) in enumerate(zip(frames,bench.dirty(frames),strict=True),1):
        seq=bench.cpu.video.blocks(parts,generation=n)
        header=bytearray(seq[0])
        assert not (int.from_bytes(header[10:12],'big')&0xff0)
        header[10:12]=(int.from_bytes(header[10:12],'big')|((255^dirty)<<4)).to_bytes(2,'big')
        seq[0]=bytes(header)
        blocks.append(seq)
    return blocks

def target(k):
    key=k.removesuffix('_spi')
    return BASE if key=='ref' else OUT/key

def run(job):
    scene,profile,hold=job
    root=OUT/'consumer'/scene
    label=f'{scene}-{profile}_spi-{hold}-16'
    elf=target(profile)/'debug/link/src/obj-nes-100/sd2snes.elf'
    digest=sha256(elf.read_bytes()).hexdigest()
    cache=root/(label+'.json')
    if cache.exists():
        prev=json.loads(cache.read_text())
        if prev.get('elf')==digest:return prev['summary']
    root.mkdir(parents=True,exist_ok=True)
    k=profile+'_spi'
    engine=timed.cpu
    original=engine.cpu.run
    class Profile(engine.Trial):
        def start(self):
            super().start()
            # Vary the ARM trace only. The actual consumer also gates credits.
            if scene.endswith('_q9'):
                self.peer.delay=9
    def consume(*args,**kwargs):
        kwargs.update(board=199,sink=DEST/'sink-program.hex')
        return original(*args,**kwargs)
    with patch.object(engine.cpu,'run',consume),patch.multiple(engine,Trial=Profile,root=target,scenes=stream,OUT=root,instrument=timed.aligned):
        label,rows=engine.test((scene,k,hold,16),charge_preseal=True)
    raw=(root/'timed'/label/'events').read_text()
    events=[s.split() for s in raw.splitlines()]
    end=[int(e[1]) for e in events if e[0]=='final']
    assert len(end)==2+len(rows)
    timed.annotate(rows,events,end)
    anchor=max(int(e[1]) for e in events if e[0]=='vb' and int(e[1])<end[1])+16000
    assert end[1]<anchor+hold*21.47727
    edges=[int(e[1]) for e in events if e[0]=='vb' and anchor<int(e[1])<=end[-1]]
    r=dict(name=profile,hold_us=hold,vblank=len(edges),from_anchor_ms=timed.ms(end[-1]-anchor),
           seal_to_display_ms=round(sum(x['display_ms']-x['seal'] for x in rows),3),
           pending_bytes=sum(x['remaining'] for x in rows),
           pre_bytes=sum(x['pre_bytes'] for x in rows),
           tile_return_ms=round(sum(x['tile_last'] for x in rows),3),
           last_line=max(x['line'][0] for x in rows))
    r['after246']=sum(x['line'][0]>246 for x in rows)
    assert all(225<=x['line'][0]<262 for x in rows)
    (root/(label+'.json')).write_text(json.dumps(dict(summary=r,rows=rows,elf=digest),indent=2))
    print(scene,r,flush=True)
    return r

def main(scene,profiles,holds):
    with ZipFile(PRIOR/'handoff/NES-1448-DEBUG-SD-ROOT.zip') as z:
        assert z.read('sd2snes/nes-lag.bi3')==(DEST.parent.parent/'nes-lag.bi3').read_bytes()
    assert (DEST/'sink-program.hex').read_bytes()==(DEST.parent/'fit/inputs/sink-program.hex').read_bytes()
    jobs=[(scene,k,int(h)) for h in holds.split(',') for k in profiles.split(',')]
    with ProcessPoolExecutor(2) as pool:
        data=list(pool.map(run,jobs))
    (OUT/'consumer'/scene/(profiles.replace(',','-')+'.json')).write_text(json.dumps(data,indent=2))

if __name__=='__main__':main(*sys.argv[1:])
