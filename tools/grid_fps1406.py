# SPDX-License-Identifier: MIT
"""Run the established 3-generation linked comparison on the 1406 output tree."""
from prepare_fps1406 import OUT
import replay_fps1405 as replay, credit_fps1405 as credit, return_fps1405 as receipt
from package_fps1406 import pairs,edge,sweep
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from unittest.mock import patch
import sys

def run(args):
    trial,mode,pair=args
    folder=OUT/'timing'/trial/(pair.replace('/','-')+'-'+mode)
    path=folder/'row.json'
    with patch.object(replay,'OUT',OUT),patch.object(credit,'OUT',OUT),patch.object(receipt,'OUT',OUT):
        # Keep all input snapshots from the preceding 1405 control.
        with patch.object(replay,'scene',old_scene),patch.object(credit,'scene',old_scene),patch.object(receipt,'scene',old_scene):
            replay.run(args)
            credit.measure(args)
            if not (folder/'receipt.json').exists():receipt.job(path)

orig=replay.scene
def old_scene(end):
    from prepare_fps1406 import LAST05
    with patch.object(replay,'OUT',LAST05):
        return orig(end)

if __name__=='__main__':
    group=sys.argv[3:] or list(dict.fromkeys(pairs+edge+sweep))
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(run,product(sys.argv[1].split(','),sys.argv[2].split(','),group)))
