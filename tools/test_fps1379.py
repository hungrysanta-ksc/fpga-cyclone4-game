# SPDX-License-Identifier: MIT
import capture_fps1379 as far, capture_fps1373 as near, test_fps1370 as test
from prepare_fps1378 import OLD,TREE
import sys,shutil
root=far.OUT/sys.argv[1]
for case in sys.argv[2:]:
    if case.startswith('u'):
        if not (root/TREE).exists():shutil.copytree(OLD/'fit01'/TREE,root/TREE)
        test.state=far.state if int(case[1:])>1000 else near.state
        test.sample(root,case,1)
    elif case in ('shared','guards','receipts','dots','overlap'):
        import runpy
        from unittest.mock import patch
        import prepare_fps1377 as old
        with patch.object(old,'OUT',far.OUT),patch.object(sys,'argv',['test_fps1377.py',root.name,case]):
            runpy.run_module('test_fps1377',run_name='__main__')
    else:
        from tail_fps1379 import check
        check(root,case)
