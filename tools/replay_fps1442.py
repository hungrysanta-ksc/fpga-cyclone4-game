# SPDX-License-Identifier: MIT
"""Require matching source pixels on each bank and compare tile upload counts."""
import json
import re
from hashlib import sha256
from prepare_fps1442 import ARM,OUT,MODES
from play_fps1442 import GAMES,rtl
from test_fps1442 import ROOT
from replay_fps1432 import Trial,fields,layout,play


def check_game(game):
    key=GAMES[game][1]
    chip,tree,words=rtl.GAMES[game]
    folder=OUT/'play'
    log=(folder/(key+'-vsim.log')).read_text(errors='replace')
    assert 'PASS SAVE STOP cold LOAD 64 fetches 61440 pixels' in log and '# Errors: 0,' in log
    slot=(folder/(key+'-gameplay.bin')).read_bytes()
    assert len(slot)==words*8
    pattern=slot[1800:1800+(262144 if tree=='n19r' else 8192)]
    pins=(folder/(key+'-pins.txt')).read_bytes()
    pixels=bytes(int(color,16) for _,_,y,x,color in map(bytes.split,pins.splitlines())
                 if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344 and len(set(pixels))>1
    results=dict(slot_bytes=len(slot),pins_sha256=sha256(pins).hexdigest(),colors=len(set(pixels)))
    for path,name in [(ROOT/'original','prior'),(ROOT,'blank')]:
        parts=fields(key,OUT=path,edition=1338)
        r=(path/f'replay-1338-{key}-vsim.log').read_text()
        assert 'owned=1 valid=1 errors=0000000 patcherr=00 rows=224' in r
        if name=='blank':
            events,zero,folded=map(int,re.search(r'CHECK events=(\d+) zero_bg=(\d+) folded=(\d+)',r).groups())
            assert 0<folded<=zero<=events
            results.update(events=events,blank_events=zero,folded=folded)
        passes=[]
        for mode in MODES:
            runner=Trial(ARM,mode,layout(ARM,mode))
            counts=[]
            data=play(runner,chip,[(parts,pattern,pixels)]*4,dirty_pages=[255,0,0,0],uploads=counts)
            passes.append(dict(uploads=counts,groups=len(parts[0])//33,objects=len(parts[2]),
                               pixels_sha256=data['pixels_sha256']))
        assert passes[0]==passes[1]
        results[name]=passes[0]
    assert results['prior']['pixels_sha256']==results['blank']['pixels_sha256']
    print(game,results,flush=True)
    return results


if __name__=='__main__':
    summary={game:check_game(game) for game in GAMES}
    (OUT/'replay.json').write_text(json.dumps(summary,indent=2)+'\n')
