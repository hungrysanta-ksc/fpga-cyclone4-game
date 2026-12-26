# SPDX-License-Identifier: MIT
"""Same pin captures and exact input bytes under two codec implementations."""
from prepare_fps1387 import OUT,REPO,TREE,RTL
from capture_fps1387 import state
import test_fps1370 as bench, test_fps1380 as sender
from test_fps1372 import spi
from plan_cart1106 import fields
from unittest.mock import patch
import json
cases=((1858,1860,1862),(2106,2108,2110),(3316,3318,3320),(3334,3336,3338))
def measure(root,task):
    if task=='repair':
        tb=(REPO/'tools/repair_fps1387.sv').read_text()
        logic=(root/TREE/'nes_live_joint.sv').read_text().split('// receipt1386 begin')[1].split('// receipt1386 end')[0]
        tb=tb.replace('// INSERT_RECEIPT',logic)
        spi.run('repair',root/TREE,'repair1387',tb,'nes_chr_snapshot',OUT=root)
        return
    keys=['u'+str(i) for seq in cases for i in seq]
    if task=='pins':
        bench.state=state
        for k in keys:
            if not (root/'wide1'/('replay-1117-'+k+'-vsim.log')).exists():
                bench.sample(root,k,1)
        return
    def parts(k):return fields(k,OUT=root/'wide1',edition=1117)
    run=spi.run
    def active(name,board,top,tb,*a,**kw):
        tb=tb.replace("dut(1'b0,1'b0,1'b0,clk","dut(2'd0,1'b0,1'b0,1'b0,clk")
        return run(name,board,top,tb,*a,**kw)
    dst=root/task
    dst.mkdir(exist_ok=True)
    with patch.object(spi,'run',active),patch.object(sender,'parts',parts),patch.object(sender,'RTL',RTL if task=='old' else root):
        sender.wire(dst,keys)
    if task=='new':
        a,b=[json.loads((root/x/'d1.json').read_bytes()) for x in ('old','new')]
        for k in keys:
            assert [x[1] for x in a[k]]==[x[1] for x in b[k]]
            print(k,sum(x[0] for x in a[k]),sum(x[0] for x in b[k]),flush=True)
