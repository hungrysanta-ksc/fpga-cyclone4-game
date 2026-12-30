# SPDX-License-Identifier: MIT
"""Check the actual v1.25 transition against the ARM output in both banks."""
from pathlib import Path
from prepare_fps1442 import OUT,ARM,MODES
from test_fps1442 import spi,change,FILES,M5,MLOAD,MONITOR
from replay_fps1432 import Trial,fields,layout,play

def check():
    d=OUT/'battle'
    key='dqk'
    updates=(d/'dqk-updates.txt').read_text().splitlines()
    raw=bytearray(8192)
    ids=set()
    for line in updates:
        a,v=(int(x,16) for x in line.split())
        raw[a]=v
        ids.add(a)
    assert len(ids)==8192
    print('CHR writes',len(updates),'last',updates[-1])
    pins=d/'dqk-pins.txt'
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=change(tb,' nes_native_frame201 #',M5+' nes_native_frame201 #')
    tb=change(tb,' dut('," dut(.snapshot_conflict(1'b0),.blank_bg(blank),")
    tb=change(tb,'repeat(17000)tick();',MLOAD)
    tb=change(tb,' task tick;',MONITOR+' task tick;')
    log=spi.run('replay-1338-'+key,OUT/'m5f/m5f','replay1106',tb,
                FILES.replace('nes_checkpoint_memory','nes_chr_snapshot'),OUT=d,pins=pins,chr_bytes=bytes(raw))
    print(next(l for l in log.splitlines() if 'CAPTURE pins=' in l))
    assert 'owned=1 valid=1 errors=0000000 patcherr=00 rows=224' in log
    parts=fields(key,OUT=d,edition=1338)
    pixels=bytes(int(color,16) for _,_,y,x,color in map(bytes.split,pins.read_bytes().splitlines())
                 if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344 and len(set(pixels))>1
    hashes=set()
    for mode in MODES:
        result=play(Trial(ARM,mode,layout(ARM,mode)),0xc1,[(parts,bytes(raw),pixels)]*4,dirty_pages=[255,0,0,0])
        hashes.add(result['pixels_sha256'])
    assert len(hashes)==1
    print('PASS battle pixels',hashes)

if __name__=='__main__':check()
