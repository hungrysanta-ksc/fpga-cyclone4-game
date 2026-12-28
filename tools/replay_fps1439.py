# SPDX-License-Identifier: MIT
"""Validate reconstructed pixels against PPU pins with both linked transmitters."""
from hashlib import sha256
import json
from struct import unpack_from
from unittest.mock import patch
import replay_fps1438 as old
from prepare_fps1439 import ARM, BASE, OUT, MODES, PRIOR
from test_fps1439 import ROOT, PALACE, SCENE


def palace():
    log=(PALACE/f'replay-1338-{SCENE}-vsim.log').read_text()
    assert 'valid=0 errors=0000800 patcherr=00 rows=224 groups=32 objects=16' in log
    raw=(PALACE/(SCENE+'.trace')).read_bytes().split(b'\n',1)[1]
    assert unpack_from('<II',raw,4388+8192)==(0,65536)
    pattern=raw[4384+12+8192:4384+12+8192+65536]
    pins=(ROOT/(SCENE+'-pins.txt')).read_bytes()
    assert (PALACE/(SCENE+'-pins.txt')).read_bytes()==pins
    pixels=bytes(int(color,16) for _,_,y,x,color in map(bytes.split,pins.splitlines())
                 if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    parts=old.fields(SCENE,OUT=ROOT,edition=1338)
    assert len(pixels)==57344 and len(parts[2])==16 and not parts[3] and not parts[7]
    assert len(parts[0])==29*33
    assert [i for i,w in enumerate(parts[1]) if i%8 and w>>3!=parts[1][i-1]>>3]==[137,153,169,185,201]
    assert sum(i%8==0 or w>>3!=parts[1][i-1]>>3 for i,w in enumerate(parts[1]))==33
    return (parts,pattern,pixels),sha256(pins).hexdigest()


def run():
    frame,pins=palace()
    with patch.object(old,'ROOT',ROOT):
        (ROOT/'ten-writes.txt').write_bytes((PRIOR/'capture/ten-writes.txt').read_bytes())
        opening,masks=old.capture()
    assert masks==[255]+[0]*7
    reports=[]
    for mode in MODES:
        def play(frames,pages):
            r=old.Trial(ARM,mode,old.layout(ARM,mode))
            counts=[]
            result=old.play(r,0xbf,frames,False,dirty_pages=pages,uploads=counts)
            return dict(tiles=counts,pixels=result['pixels_sha256'])
        start=play(opening,masks)
        assert start['tiles']==[100,100]+[1]*6
        # Test both resident banks and a return to an unchanged bank.
        court=play([frame]*3,[255,0,0])
        # Back-to-back scene changes are stress inputs, not measured gameplay.
        combined=play(opening+[frame]*3+opening,masks+[255,0,0]+masks)
        reports.append(dict(opening=start,palace=court,combined=combined))
    assert reports[0]==reports[1]
    result=dict(pins_sha256=pins,groups_before=33,groups_after=29,
                pixels_checked_per_frame=57344,**reports[0])
    (OUT/'replay.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)


if __name__=='__main__':
    run()
