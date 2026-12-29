# SPDX-License-Identifier: MIT
"""Check JBK pins against Mesen, then replay the raw D1 blocks on both ARM links.

With local ROM and generated board directories present, run jbr1451_scene.py
at 4800 and 4801 separately. Run jbr1451_test.ps1 through the FLOAT wrapper
(JBK_TRIAL=trial06), then python tools/jbr1451_arm.py beta. No ROM or state
included. This single gameplay NMI uses direct preloading of the middle CHR
store and an archive canary for unreferenced SRAM banks 1 and 2. The geometry
comparison is bijective by visible color class, independent of RGB gain. The
4 iterations replay the same observed frame and only rebind generation. No
throughput, continuous power-on, audio or physical display test is implied.
"""
from collections import Counter,defaultdict
from hashlib import sha256
from unittest.mock import patch
from PIL import Image
import sys,json
from jbr1451_scene import OUT
from replay_fps1432 import Trial, fields, layout, play, video

def main(arm):
    root=OUT/'trial06'
    log=(root/'replay-1451-jbk-vsim.log').read_text(errors='replace')
    wire=[bytes.fromhex(line[7:]) for line in log.splitlines() if line.startswith('# WIRE ')]
    assert wire and 'PASS checked D0 D1 D2 D3 ' in log and '# Errors: 0,' in log
    parts=fields('jbk',OUT=root,edition=1451)
    assert len(parts[5])==32 and max(parts[0])<65536
    slot=(root/'sim/jbk-gameplay.bin').read_bytes()
    pattern=slot[1800:1800+262144]
    assert len(slot)==300808 and len(pattern)==262144
    pins=(root/'sim/jbk-pins.txt').read_bytes()
    pixels=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,pins.splitlines()) if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344 and len(set(pixels))>1
    with Image.open(OUT/'ref/jbk4801/jbk.png') as ref:
        assert ref.size==(256,240)
        rgb=ref.convert('RGB').crop((0,8,256,232)).tobytes()
    hist=defaultdict(Counter)
    for i,c in enumerate(pixels):
        hist[c][rgb[3*i:3*i+3]]+=1
    good={c:h.most_common(1)[0][0] for c,h in hist.items()}
    diff=sum(good[c]!=rgb[3*i:3*i+3] for i,c in enumerate(pixels))
    facts=dict(bytes=sum(map(len,wire)),blocks=len(wire),groups=len(parts[0])//33,objects=len(parts[2]),pins_sha256=sha256(pins).hexdigest(),
               colors=len(hist),unique_rgb_classes=len(set(good.values())),mesen_differences=diff,pixels=len(pixels))
    print(facts,flush=True)
    assert diff==0 and len(set(good.values()))==len(hist),facts
    print("PASS Mesen 4801 geometry: 57344 pixels, "+str(len(hist))+" one-to-one color classes")
    def blocks(parts,generation):
        result=[]
        offset=0
        for block in wire:
            raw=bytearray(block)
            p=0
            while p<len(raw):
                k=raw[p]>>5
                width=(8,1,7,5,7,1,2,8)[k]
                if k==0:
                    assert int.from_bytes(raw[p:p+2],'big')==offset+4096
                    n=min(4,len(parts[0])-offset)
                    assert n>0 and raw[p+4:p+12]==bytes(8-2*n)+b''.join(c.to_bytes(2,'big') for c in parts[0][offset:offset+n])
                    offset+=n
                raw[p+2:p+4]=generation.to_bytes(2,'big')
                p+=4+width
            assert p==len(raw)
            result.append(bytes(raw))
        assert offset==len(parts[0])
        return result
    for mode in ('debug','release'):
        runner=Trial(arm,mode,layout(arm,mode))
        counts=[]
        with patch.object(video,'blocks',blocks):
            info=play(runner,0xc8,[(parts,pattern,pixels)]*4,mark_unchanged=False,uploads=counts)
        assert runner.peer.sent==runner.peer.retired
        facts[mode]=info
        print(mode,info,flush=True)
    assert facts['debug']['pixels_sha256']==facts['release']['pixels_sha256']
    (root/('arm-'+arm.name+'.json')).write_text(json.dumps(facts,indent=2))
    print('PASS raw 2234 records, debug/release: two cold and two warm displays per link')
if __name__=='__main__':main(OUT.parent/(sys.argv[1] if len(sys.argv)>1 else 'beta'))
