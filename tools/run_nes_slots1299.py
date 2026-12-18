# SPDX-License-Identifier: MIT
"""Keep the warm board and the same two actual credit/stride replay phases."""
from functools import partial
import sys
import stop_nes_joint1290 as stop
from unittest.mock import patch
import run_nes_slots1294 as base
import check_nes_joint1278 as checks
from stage_nes_slots1299 import ROOT
from receiver_nes_slots1298 import ROOT as OLD

def main(name,mode,scene):
    label='197-1' if scene=='title' else '1440-1'
    pairs=base.slots(label+'-wide')
    link=ROOT/name.split('_')[0]
    path=ROOT/name
    path.mkdir(exist_ok=True)
    gen=27 if scene.startswith("pause") else 67
    def replay(_,mode,part,src,board):
        return base.runtime.main(name,mode,part,src,board)
    with patch.object(base,'ROOT',path), patch.object(base,'run',replay), \
         patch.object(base,'STRIDE',ROOT/name.split('_')[1] if '_' in name else OLD/'idlemapbatch2'),patch.object(base,'PREV',link), patch.object(base,'slots',lambda _:pairs), \
         patch.object(checks,'menu',partial(checks.menu,client_root=ROOT.parent)), \
         patch.object(stop,'main',partial(stop.main,expected_dma=1152,generation=gen,output=path/("stop_"+scene))):
        base.main(label+'-warm',mode,scene.removeprefix('pause_'))

if __name__=='__main__':main(*sys.argv[1:])
