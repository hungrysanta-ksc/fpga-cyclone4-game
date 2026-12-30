# SPDX-License-Identifier: MIT
"""Rebuild actual 1449/1450 ARM packets and compare all PPU pixels."""
from pathlib import Path
import sys
from palace1450 import ROOT
import replay_fps1440 as test
from unittest.mock import patch

def fetch(key):
    data=(ROOT/(key+'.trace')).read_bytes().split(b'\n',1)[1]
    assert '# WRITE ' not in (ROOT/(key+'-vsim.log')).read_text(errors='replace')
    return ROOT,data[4384+12+8192:4384+12+8192+65536]

def replay(folder,arm,keys):
    with patch.multiple(test,ROOT=ROOT/folder,source=fetch):
        src=[test.capture(k) for k in keys]
    seq=[x for x in src for _ in range(3)]
    print('frames',len(seq),'bg_groups',[len(x[0][0])//33 for x in src])
    first=None
    for mode in ('debug','release'):
        trial=test.Trial(arm,mode,test.layout(arm,mode))
        results=[]
        report=test.play(trial,0xbf,seq,False,dirty_pages=[255 if i%3==0 else 0 for i in range(len(seq))],uploads=results)
        digest=report['pixels_sha256']
        if first is None:first=(digest,results)
        else:assert (digest,results)==first
        print(mode,digest,results)

if __name__=='__main__':
    replay(sys.argv[1],Path(sys.argv[2]),sys.argv[3:])
