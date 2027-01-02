# SPDX-License-Identifier: MIT
"""Exercise the selected linked debug firmware and audit the emitted ACK metadata."""
from arm_fps1487 import OUT,PRIOR,TARGETS,rom
from check_fps1486 import q,prev,frames,patch,fold,unpack,save,state
from struct import unpack_from
from collections import Counter
from random import Random
import json

def bucket(oam,n):
    # Independent enumeration of windows rather than the four-cell ARM histogram.
    points=[(oam[i*4],(oam[i*4+1]+7)&255) for i in range(n)]
    return min(15,max(sum(x<=px<x+32 and y<=py<min(y+32,231) for px,py in points)
                      for x in range(-16,256,16) for y in range(-16,240,16))//2)

def stats(data,count):
    assert count<=2016
    bins=[unpack_from('<6I',data,1568+24*i) for i in range(16)]
    marks=[data[1952+i//2]>>(4*(i&1))&15 for i in range(count)]
    assert Counter(marks)==Counter({i:v[0] for i,v in enumerate(bins) if v[0]})
    return bins,marks

def check():
    root=OUT/'fixed'
    m='debug'
    trial=q.c.Trial(root,m,q.c.layout(root,m))
    addr=0x20034000
    rnd=Random(1487)
    for n in (0,1,2,8,24,40,64,96,128):
        for oam in (rnd.randbytes(544),bytes([255,223,0,0])*136,bytes([0,249,0,0])*136):
            trial.uc.mem_write(addr,oam)
            assert trial.call('density1487',[addr,n])==bucket(oam,n)
    for chip,key in TARGETS.items():
        data=rom(key).read_bytes()
        trial.uc.mem_write(addr,data[:16])
        assert trial.call('nes_image_id',[addr,len(data)])==chip
        assert not trial.call('nes_image_id',[addr,len(data)-1])
        for other,crc in TARGETS.items():
            assert trial.call('target_crc1487',[chip,crc])==int(chip==other)
        for i in range(16):
            wrong=bytearray(data[:16]);wrong[i]^=1
            trial.uc.mem_write(addr,bytes(wrong))
            assert not trial.call('nes_image_id',[addr,len(data)])
        game=save(key,3 if chip==162 else 1,{162:1,124:3,152:2}[chip]).read_bytes()[36:]
        assert state(chip,key,len(data)-16,len(game),root=root,mode=m,has_battery=(chip==124),
                     gameplay=game,header_battery=False,check_lengths=True)==game
        print('target and state OK',chip,flush=True)
    result={}
    for label,chip in [('wave',162),('mn4',152),('m36',124),('mixed',162),('stress',162)]:
        f=frames(label)
        with patch.object(q.b,'fold',fold),patch.object(q.c,'unpack_raw_rows',unpack):
            ref,tx,cost=prev.run(PRIOR/'fixed',m,f,chip)
            base=q.c.Trial
            samples=[]
            class Probe(base):
                def play_frame(self,i):
                    ok=super().play_frame(i)
                    v=self.layout['nes_native_video165']
                    n=q.c.words(self,q.c.video.V+v['objects'],1)
                    oam=self.uc.mem_read(q.c.video.V+v['oam'],544)
                    samples.append((bucket(oam,n),n))
                    return ok
                def __init__(self,*args):
                    super().__init__(*args)
                    owners.append(self)
            owners=[]
            with patch.object(q.c,'Trial',Probe):
                got,records,new=prev.run(root,m,f,chip)
        assert got['pixels_sha256']==ref['pixels_sha256'] and tx==records
        t,=owners
        bins,marks=stats(t.uc.mem_read(t.symbols['ptrcache'],7616),len(f))
        assert marks==[v[0] for v in samples]
        for i,b in enumerate(bins):
            assert b[1]==sum(n for ix,n in samples if ix==i)
            assert b[2]==sum(row['obj_tiles'] for row,index in zip(got['tiles'],marks) if i==index),(i,b,samples)
        result[label]=dict(frames=len(f),pixels=got['pixels_sha256'],packets=sum(map(len,tx)),thumb_1486=cost,thumb_1487=new,
                           histogram=[row[:3] for row in bins])
        print(label,len(f),cost,new,flush=True)
    (OUT/'checked.json').write_text(json.dumps(result))
if __name__=='__main__':check()
