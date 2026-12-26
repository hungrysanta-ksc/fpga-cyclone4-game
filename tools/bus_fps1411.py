# SPDX-License-Identifier: MIT
"""Record the zero-input fade and the first color frames through the same mxr SPI sender."""
import sys,shutil
from unittest.mock import patch
from prepare_fps1407 import RTL,TREE
from arm_fps1411 import OUT
import capture_fps1411 as cap, capture_fps1373 as near
import test_fps1391 as bench

if __name__=='__main__':
    root=OUT/'return'
    if not (root/TREE).exists():shutil.copytree(RTL/TREE,root/TREE)
    def state(k):return (near if int(k[1:])<1000 else cap).state(k)
    keys=sys.argv[1:] or ['u858','u863','u1594','u1598','u1599']
    with patch.object(bench,'state',state),patch.object(sys,'argv',['test','return','pins',*keys]):
        bench.measure(root,'pins')
