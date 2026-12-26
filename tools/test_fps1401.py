# SPDX-License-Identifier: MIT
from prepare_fps1401 import OUT,RTL,TREE,sys,shutil
from unittest.mock import patch
import test_fps1391 as bench
from capture_fps1379 import state
if __name__=='__main__':
    root=OUT/'bus'
    if not (root/TREE).exists():shutil.copytree(RTL/TREE,root/TREE)
    for seq in ((3041,3042,3043),(3042,3043,3047),(3043,3047,3049)):
        keys=['u'+str(i) for i in seq]
        with patch.object(bench,'state',state),patch.object(sys,'argv',['test','bus','pins',*keys]):
            bench.measure(root,'pins')
