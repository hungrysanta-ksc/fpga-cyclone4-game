# SPDX-License-Identifier: MIT
import prepare_fps1385 as far, capture_fps1373 as near, test_fps1370 as test
from prepare_fps1378 import OLD,TREE
import sys,shutil
root=far.OUT/sys.argv[1]
for case in sys.argv[2:]:
    if case=='dirty':
        from test_fps1377 import bench,overlap
        def dirty(tb):
            return (overlap(tb)
                .replace('if(!can_start || !lease204', "changed=1;pattern++;tick();changed=0;tick();if(!can_start || !lease204")
                .replace('if(!clean || snap.reply_gen', 'if(clean || !snap.deferred || snap.reply_gen')
                .replace('read_shadow(pattern);\n   drained=0', "read_shadow(pattern-1'b1);\n   drained=0")
                .replace('drained=1;repeat(10)tick();', '''drained=1;repeat(50)tick();
   if(!snap.deferred || snap.held || conflict)$fatal(1,"partial");
   repeat(4050)tick();
   if(snap.deferred || conflict || clean)$fatal(1,"join");''')
                .replace('PASS overlap1375','PASS dirty1385'))
        for name,src in [('mxr',root/TREE),('192',root/TREE),('191',root/'shared/191'),('sh2u',root/'shared/sh2u')]:
            for phase in (1,2):
                bench.test(root,src,f'dirty-{name}-{phase}',1,phase,name=='192',dirty)
    elif case in ('defer','timing'):
        from trace_fps1385 import check
        check(root,case)
    elif case.startswith('u'):
        if not (root/TREE).exists():shutil.copytree(OLD/'fit01'/TREE,root/TREE)
        test.state=far.state if int(case[1:])>1000 else near.state
        test.sample(root,case,1)
    elif case in ('shared','guards','receipts','dots','overlap'):
        import runpy
        from unittest.mock import patch
        import prepare_fps1377 as old
        from test_fps1372 import spi
        run=spi.run
        def active(name,src,top,tb,*a,**kw):
            if '.SHARE_CLEAN(1)' in tb or top=='dots1375_tb':
                tb=tb.replace('if(!snap.held||can_start||retire_permitted204)','if(!snap.held||!can_start||retire_permitted204||snap.deferred)')
                tb=tb.replace('changed=0;pattern++;edge_check(0);','changed=0;pattern++;edge_check(2);cycle=258;')
            return run(name,src,top,tb,*a,**kw)
        with patch.object(spi,'run',active),patch.object(old,'OUT',far.OUT),patch.object(sys,'argv',['test_fps1377.py',root.name,case]):
            runpy.run_module('test_fps1377',run_name='__main__')
    else:
        from tail_fps1379 import check
        check(root,case)
