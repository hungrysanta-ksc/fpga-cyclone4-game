# SPDX-License-Identifier: MIT
"""Compare the same inputs on both display banks, with and without CHR receipts."""
import json,sys
from prepare_fps1438 import ARM, BASE, MODES
from test_fps1438 import SAVE,COUNT,ROOT,OUT
from replay_fps1432 import Trial,layout,play,fields,captured

BOARDS={'cool':(0xbf,), 'n19r':(0xbe,), 'm5j':(0xbb,), 'm5w':(0xb8,0xb9),
        'fk':(0xbd,), 'm5d':(0xb6,)}

def capture():
    pattern=bytearray(SAVE.read_bytes()[36+98*8:36+8290*8])
    writes=(ROOT/'ten-writes.txt').read_bytes().splitlines()
    frames=[]
    masks=[]
    for n in range(COUNT):
        mask=0
        for line in writes:
            num,y,addr,value=line.split()
            if int(num)!=n:continue
            assert not 8<=int(y,16)<232,(n,y)
            addr=int(addr,16)
            pattern[addr]=int(value,16)
            mask|=1<<((addr>>10)&7)
        key=f'ten{n:02d}'
        parts=fields(key,OUT=ROOT,edition=1338)
        pixels=bytes(int(color,16) for _,_,y,x,color in map(bytes.split,(ROOT/(key+'-pins.txt')).read_bytes().splitlines())
                     if 8<=int(y,16)<232 and 2<=int(x,16)<258)
        assert len(pixels)==57344
        frames.append((parts,bytes(pattern),pixels))
        masks.append(mask if n else 255)
    return frames,masks

def text_write(frame):
    # Deliberate changes to two displayed tiles and one high-bank alias.
    # These mutations are fixtures, not claims about the game script.
    parts,data,_=frame
    pattern=bytearray(data)
    frames=[]
    masks=[]
    for i,tag in enumerate((None,None,0x34e,None,0x54e,None,0x39e,None,0x34e,None)):
        mask=0
        if tag is not None:
            pattern[16*tag:16*tag+8]=bytes(x^255 for x in pattern[16*tag:16*tag+8])
            mask=1<<((tag>>6)&7)
        masks.append(mask if i else 255)
        frames.append((parts,bytes(pattern),None))
    return frames,masks


def synthetic():
    # Inject physical writes on both bank parities and force a full
    # refresh between two sequences of ordinary page changes.
    parts,data,_=captured(1,0)
    pattern=bytearray(data)
    frames=[]
    masks=[255,0,0,0,1,0,0,2,0,0,4,0,0,255,0,0]
    for mask in masks:
        if mask and mask!=255:
            for j in range(1024*(mask.bit_length()-1),1024*mask.bit_length()):
                pattern[j]^=0x55
        frames.append((parts,bytes(pattern),None))
    return frames,masks

def pair(mode,board,frames,masks):
    result={}
    for key,arm,dirty in [('all',BASE,None),('page',ARM,masks)]:
        r=Trial(arm,mode,layout(arm,mode))
        uploads=[]
        report=play(r,board,frames,False,dirty_pages=dirty,uploads=uploads)
        result[key]=dict(tiles=uploads,sha256=report['pixels_sha256'],
                         e9_bytes=sum(len(t) for t in r.trace if t[0]==233))
    assert result['all']['sha256']==result['page']['sha256']
    assert sum(result['page']['tiles'])<sum(result['all']['tiles'])
    return result

if __name__=='__main__':
    real='slot' in sys.argv
    frames,masks=capture() if real else synthetic()
    out=dict(dirty=masks,images={})
    for name,boards in BOARDS.items():
        if real and name!='cool':continue
        for board in boards:
            pages=[255 if m else 0 for m in masks] if name=='m5d' else masks
            a,b=[pair(mode,board,frames,pages) for mode in MODES]
            assert a==b
            out['images'][f'{board:02x}']=a
            print(name,board,a,flush=True)
    if real:
        changes,pages=text_write(frames[0])
        a,b=[pair(mode,0xbf,changes,pages) for mode in MODES]
        assert a==b
        wrong=Trial(ARM,'release',layout(ARM,'release'))
        missed=play(wrong,0xbf,changes,False,dirty_pages=[255]+[0]*(len(pages)-1))
        assert missed['pixels_sha256']!=a['all']['sha256']
        out['text_fixture']=dict(dirty=pages,stale_detected=True,**a)
    (OUT/('real.json' if real else 'synthetic.json')).write_text(json.dumps(out,indent=2)+'\n')
