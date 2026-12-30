# SPDX-License-Identifier: MIT
"""Compare the emitted map, OAM and tile packets with the original PPU pins."""
import json
from hashlib import sha256
from prepare_fps1440 import ARM, OUT, MODES
from test_fps1440 import ROOT, SCENE, MOVE, WALK, source
from replay_fps1438 import Trial, fields, layout, play


def capture(key):
    origin,pattern=source(key)
    pins=(ROOT/(key+'-pins.txt')).read_bytes()
    assert pins==(origin/(key+'-pins.txt')).read_bytes()
    pixels=bytes(int(color,16) for _,_,y,x,color in map(bytes.split,pins.splitlines())
                 if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    parts=fields(key,OUT=ROOT,edition=1338)
    return parts,pattern,pixels


def run():
    assert 'valid=0 errors=0000800' in (WALK/f'replay-1338-{MOVE}-vsim.log').read_text()
    assert 'PASS dirty restore lanes and BG exclusions' in (OUT/'blank-vsim.log').read_text()
    opening=[capture(f'ten{i:02d}') for i in range(8)]
    court,move=capture(SCENE),capture(MOVE)
    assert len(move[0][0])==24*33 and len(move[0][2])==22
    seq=opening+[court]*3+[move]*3+opening
    dirty=[255 if not i or seq[i-1][1]!=fr[1] else 0 for i,fr in enumerate(seq)]
    results=[]
    for mode in MODES:
        m=Trial(ARM,mode,layout(ARM,mode))
        counts=[]
        data=play(m,0xbf,seq,False,dirty_pages=dirty,uploads=counts)
        results.append(dict(uploads=counts,pixels_sha256=data['pixels_sha256'],
                            walk=json.loads((OUT/f'walk-{mode}.json').read_bytes())))
    assert results[0]==results[1]
    data=dict(results[0],pins_sha256=sha256((ROOT/(MOVE+'-pins.txt')).read_bytes()).hexdigest(),
              opening_groups=len(opening[0][0][0])//33,palace_groups=len(court[0][0])//33,
              moving_groups=len(move[0][0])//33,unique_pin_inputs=10)
    (OUT/'replay.json').write_text(json.dumps(data,indent=2)+'\n')
    print('PASS',data)


if __name__=='__main__':
    run()
