# SPDX-License-Identifier: MIT
"""Replay post-load captures through the 1445 debug and release ARM.
Compare the output of both display banks against NES pin samples. Four
iterations use the same frame, so this checks content and not throughput.
"""
import argparse
from hashlib import sha256
import json
from unittest.mock import patch
from PIL import Image

from prepare_cart1445 import ARM, OUT, MODES, GAMES, rom
from replay_fps1432 import Trial, fields, layout, play, video
from test_cart1445 import CARTS


def root_for(key, prior):
    return OUT / {'gim':'gim' if prior else 'gim/extended', 'lag':'lag/live', 'jbr':'jbr'}[key]


def capture(key, folder):
    chip, _, words=GAMES[key]
    slot=(folder/f'{key}-gameplay.bin').read_bytes()
    assert len(slot)==8*words
    if key=='lag':
        pattern=slot[1800:1800+8192]
    else:
        _,prg,chr_,_=CARTS[key]
        pattern=rom(key).read_bytes()[16+(1<<prg):]
        assert len(pattern)==1<<chr_
    pins=(folder/f'{key}-pins.txt').read_bytes()
    pixels=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,pins.splitlines())
                 if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344 and len(set(pixels))>1
    # Compare spatial color classes. RGB gain and emphasis are not measured.
    with Image.open(OUT/(key+'-next.png')) as ref:
        assert ref.size==(256,240)
        rgb=ref.convert('RGB').crop((0,8,256,232)).tobytes()
    colors={}
    for i,code in enumerate(pixels):
        color=rgb[3*i:3*i+3]
        assert colors.setdefault(code,color)==color, (key,i%256,i//256,code)
    assert len(set(colors.values()))==len(colors)
    log=(folder/f'replay-1445-{key}-vsim.log').read_text(errors='replace')
    assert 'owned=1 valid=1 errors=0000000 patcherr=00 rows=224' in log and '# Errors: 0,' in log
    parts=fields(key,OUT=folder,edition=1445)
    assert len(parts[5])==32 and max(parts[0]) < 1<<(18 if key=='jbr' else 16)
    facts=dict(board=chip,slot_bytes=len(slot),chr_bytes=len(pattern),
               pins_sha256=sha256(pins).hexdigest(),colors=len(set(pixels)),
               source_sha256=sha256(pixels).hexdigest(),visible_pixels=len(pixels),
               mesen_geometry_pixels=len(pixels),groups=len(parts[0])//33,objects=len(parts[2]))
    return (parts,pattern,pixels),facts


def replay(key,frame,mode):
    runner=Trial(ARM,mode,layout(ARM,mode))
    encode=video.blocks
    def blocks(parts,generation):
        # JBR captures already have 18-bit cells. ROM boards reject any
        # CHR dirty flags. LAG supports 2234 page masks for copied RAM.
        return encode(parts,wide=key=='jbr',generation=generation)
    counts=[]
    with patch.object(video,'blocks',blocks):
        data=play(runner,GAMES[key][0],[frame]*4,mark_unchanged=False,
                  dirty_pages=[255,0,0,0] if key=='lag' else None,uploads=counts)
    assert runner.peer.sent==runner.peer.retired
    data.update(tile_uploads=counts)
    return data


def verify(key,prior=False):
    folder=root_for(key,prior)
    frame,facts=capture(key,folder)
    modes=[replay(key,frame,m) for m in MODES]
    assert len(modes)==2 and modes[0]==modes[1]
    facts.update(modes[0],debug_release_equal=True)
    print('PASS',key,folder.name,facts,flush=True)
    return facts


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('keys',nargs='*')
    parser.add_argument('--prior',action='store_true',help='use the earlier GIM input folder')
    opts=parser.parse_args()
    for key in opts.keys or (['gim'] if opts.prior else list(GAMES)):
        verify(key,opts.prior)
