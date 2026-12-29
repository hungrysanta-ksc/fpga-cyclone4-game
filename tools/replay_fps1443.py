# SPDX-License-Identifier: MIT
"""Reconstruct every visible pixel from compiled ARM packets and pinned PPU reads."""
from unittest.mock import patch
import json,sys
from check_fps1443 import pattern
from prepare_fps1443 import OUT,BASE,ARM,MODES
from replay_fps1432 import Trial,fields,layout,play,video

def frame(dest,key):
    pins=dest/(key+'.txt')
    parts=fields(key,OUT=dest,edition=1338)
    pixels=bytes(int(color,16) for _,_,y,x,color in map(bytes.split,pins.read_bytes().splitlines())
                 if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344 and len(set(pixels))>1
    return (parts,pattern(key.startswith('item')),pixels)

def test(dest,arm,mode,key,keys):
    frames=[frame(dest,k) for k in keys]
    counts=[]
    fn=video.blocks
    def blocks(parts,generation):
        data=fn(parts,generation=generation)
        if key=='boss' and generation>=3 and arm==ARM:
            hdr=bytearray(data[0])
            assert hdr[4:6]==b'\x22\x34'
            hdr[4:6]=b'\x22\x35'
            hdr[10:12]=(int.from_bytes(hdr[10:12],'big')|(76<<4)).to_bytes(2,'big')
            data[0]=bytes(hdr)
        return data
    runner=Trial(arm,mode,layout(arm,mode))
    with patch.object(video,'blocks',blocks):
        data=play(runner,0xc1 if key=='boss' else 0x7d,frames,mark_unchanged=False,
                  dirty_pages=([255,255,2,2] if arm==BASE else None) if key=='boss' else [255,0,0,0,0],uploads=counts)
    data['tile_uploads']=counts
    data['distinct_images']=len(set(t[2] for t in frames))
    print(dest.name,key,mode,counts,data['trace'][-1],flush=True)
    return data

def main(short):
    report={}
    for key,keys in [('item',['item0']*5 if short else ['item0','item1','item2','item2','item2']),('boss',['boss']*4)]:
        report[key]={}
        for root,arm in [('before',BASE),('after',ARM)]:
            results=[test(OUT/root,arm,m,key,keys) for m in (['release'] if short else MODES)]
            assert results[0]==results[-1]
            report[key][root]=results[0]
        assert report[key]['before']['pixels_sha256']==report[key]['after']['pixels_sha256']
    if not short:(OUT/'replay.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':main('short' in sys.argv)
