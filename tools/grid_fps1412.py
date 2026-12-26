# SPDX-License-Identifier: MIT
"""Use unchanged 1406 fixtures with new ARM links and output folders."""
from prepare_fps1407 import OUT as LAST07, LAST06, PREVIOUS, sys
OUT=LAST07.parent/"nes-window1412"
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from unittest.mock import patch
import grid_fps1406 as grid
import chain_fps1406 as chain
from package_fps1406 import pairs,edge,sweep

keys=list(dict.fromkeys(pairs+edge+sweep))
boundary=['1585/'+str(i) for i in range(132000,134001,500)]
phases=(3343,3344,3347,3349,3351,3350,3352)
stress=(3343,3347,3349,3351)
source=chain.load
baseline=grid.old_scene

def scene(end):
    if end not in (3043,3047,3049):
        return baseline(end)
    # The 50 s capture used the 1379 Mesen snapshots, not the 1387 set.
    import capture_fps1379 as capture
    with patch.object(chain.prev,'state',capture.state):
        return baseline(end)

late=[str(i)+'/'+str(delay) for i in (3043,3047,3049) for delay in (5200,26000,133000)]

def actual(end):
    with patch.object(chain,'OUT',LAST06):
        return source(end)

def run(args):
    if len(args)==3:
        with patch.object(grid,'OUT',OUT):
            replay,credit=grid.replay,grid.credit
            with patch.object(replay,'OUT',OUT),patch.object(credit,'OUT',OUT),patch.object(replay,'scene',scene),patch.object(credit,'scene',scene):
                replay.run(args)
                credit.measure(args)
    else:
        with patch.object(chain,'load',actual),patch.object(chain,'OUT',OUT),patch.object(chain,'PREVIOUS',PREVIOUS):
            chain.job(args)

if __name__=='__main__':
    names=sys.argv[1].split(',')
    modes=sys.argv[2].split(',')
    target=sys.argv[3:]
    if target==['chain']:
        jobs=list(product(names,modes,phases,(5100,5600)))+list(product(names,modes,stress,(8000,)))
    elif target==['stress']:
        jobs=list(product(names,modes,stress,(8000,)))
    elif target==['late']:
        jobs=list(product(names,modes,late))
    elif target==['main']:
        jobs=list(product(names,modes,dict.fromkeys(keys+boundary)))
    else:jobs=list(product(names,modes,target or keys))
    with ProcessPoolExecutor(3) as pool:list(pool.map(run,jobs))
