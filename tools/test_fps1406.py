# SPDX-License-Identifier: MIT
from prepare_fps1406 import OUT,RTL,TREE,sys,shutil
from unittest.mock import patch
import test_fps1391 as bench
from capture_fps1387 import state
LATE={k:tuple(range(k-12,k+1,2)) for k in (3343,3344)}
if __name__=='__main__':
    root=OUT/'bus'
    if not (root/TREE).exists():shutil.copytree(RTL/TREE,root/TREE)
    for seq in LATE.values():
        keys=['u'+str(i) for i in seq]
        if (root/keys[-1]/'d1.json').is_file(): continue
        print('capture',keys,flush=True)
        with patch.object(bench,'state',state),patch.object(sys,'argv',['test','bus','pins',*keys]):
            bench.measure(root,'pins')
