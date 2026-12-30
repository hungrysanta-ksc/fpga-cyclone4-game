# SPDX-License-Identifier: MIT
"""Replay actual Korean map packets with two independent banks and a delayed output peer.

SPI times count simulated transfer bytes at configured line rates, excluding
software, queue stalls and inter-packet intervals. The peer is not a wall clock.
"""
from PIL import Image
from collections import defaultdict,Counter
from unittest.mock import patch
from hashlib import sha256
import json,sys
from town1452 import OUT, JBR, slot
from wire_galaga1304 import REGS
import replay_fps1432 as cpu

class Bench(cpu.Trial):
    def start(self):
        self.rx=[]
        super().start()
    def transfer(self,uc,addr,size,userdata):
        _,txptr,_,n=(uc.reg_read(reg) for reg in REGS)
        op=uc.mem_read(txptr,1)[0]
        self.rx.append((op,n))
        return super().transfer(uc,addr,size,userdata)
    def play_frame(self,g):
        pos=len(self.rx)
        success=super().play_frame(g)
        self.frames.append(self.rx[pos:])
        return success

def load(n):
    if n=='ref':
        src=JBR/'trial06'
        pins=src/'sim'
        pattern=(pins/'jbk-gameplay.bin').read_bytes()[1800:263944]
    else:
        src=pins=OUT/f'frame{n}'
        pattern=slot()[1800:263944]
    log=(src/'replay-1451-jbk-vsim.log').read_text(errors='replace')
    assert 'PASS checked D0 D1 D2 D3 ' in log and '# Errors: 0,' in log
    parts=cpu.fields('jbk',OUT=src,edition=1451)
    raw=(pins/'jbk-pins.txt').read_bytes()
    pix=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,raw.splitlines()) if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pix)==57344 and len(set(pix))>1
    wire=[bytes.fromhex(line[7:]) for line in log.splitlines() if line.startswith('# WIRE ')]
    return (parts,pattern,pix),wire

def rebind(source,generation,mask):
    result=[]
    for block in source:
        raw=bytearray(block)
        p=0
        while p<len(raw):
            kind=raw[p]>>5
            if raw[p:p+2]==b'\xe0\x00':
                assert raw[p+4:p+6]==b'\x22\x34' and not (int.from_bytes(raw[p+10:p+12],'big')&0xff8)
                raw[p+10:p+12]=(int.from_bytes(raw[p+10:p+12],'big')|(mask<<4)).to_bytes(2,'big')
            raw[p+2:p+4]=generation.to_bytes(2,'big')
            p+=4+(8,1,7,5,7,1,2,8)[kind]
        assert p==len(raw)
        result.append(bytes(raw))
    return result

def bench(arm,mode,frames,sources,use_receipt,fast):
    runner=Bench(arm,mode,cpu.layout(arm,mode))
    runner.frames=[]
    def blocks(parts,generation):
        return rebind(sources[generation-1],generation,255 if generation>1 and use_receipt else 0)
    counts=[]
    with patch.object(cpu.video,'blocks',blocks),patch.object(cpu,'DIRECT_COLUMNS',cpu.DIRECT_COLUMNS+(200,)):
        result=cpu.play(runner,200,frames,mark_unchanged=False,uploads=counts)
    assert runner.peer.sent==runner.peer.retired
    info=[]
    for g,transactions in enumerate(runner.frames):
        def total(ops):
            return sum(size for op,size in transactions if op in ops)
        all_bytes=sum(size for op,size in transactions)
        service=sum(size/(5.25 if fast and op in [208,209,210,211,224,225,232,233,234] else 2.625) for op,size in transactions)
        info.append(dict(tiles=counts[g],input_bytes=total([208,209,210,211]),e9=total([233]),payload=all_bytes,polls=sum(op in (224,232) for op,n in transactions),wire_ms=round(service*8/1000,4)))
    result['traffic']=info
    return result

def geometry(data):
    matches=[]
    for i,((parts,pattern,pix),_) in enumerate(data):
        with Image.open(OUT/f'ref/jbk{147+i}/jbk.png') as image:
            rgb=image.convert('RGB').crop((0,8,256,232)).tobytes()
        classes=defaultdict(Counter)
        for j,c in enumerate(pix):
            classes[c][rgb[3*j:3*j+3]]+=1
        bijection={c:h.most_common(1)[0][0] for c,h in classes.items()}
        diff=sum(bijection[c]!=rgb[3*j:3*j+3] for j,c in enumerate(pix))
        matches.append(dict(frame=147+i,pixels=len(pix),colors=len(classes),mesen_colors=len(set(bijection.values())),
                            differences=diff,sha=sha256(pix).hexdigest(),fine_x=(parts[4][0]>>30)&7))
    print('Mesen color class comparison',matches,flush=True)
    (OUT/'geometry.json').write_text(json.dumps(matches,indent=2)+'\n')
    return matches

def run(tag='column',scene='ref'):
    target=OUT.parent/tag
    data=[load('ref')]*4 if scene=='ref' else [load(i) for i in range(4)]
    frames,sources=zip(*data)
    if scene!='ref':
        geometry(data)
        log=(OUT/'rtl/sim/jbk-vsim.log').read_text(errors='replace')
        assert 'CHRWRITE' not in log and 'PASS pin capture' in log
    report={}
    for mode in ('release','debug'):
        for name,arm,flag,fast in [('baseline',JBR.parent/'beta',False,False),('changed',target,True,True)]:
            key=mode+'-'+name
            r=report[key]=bench(arm,mode,frames,sources,flag,fast)
            print(key,r['pixels_sha256'][:10],r['traffic'][2:],flush=True)
            assert r['pixels_sha256']==next(iter(report.values()))['pixels_sha256']
    (OUT/(tag+'-'+scene+'.json')).write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':run(*sys.argv[1:])
