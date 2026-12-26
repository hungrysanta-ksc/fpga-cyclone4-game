# SPDX-License-Identifier: MIT
"""Replay the unassisted transition and collect real pin geometry and D1 blocks."""
from prepare_fps1388 import OUT as LAST,REPO,TREE
OUT=LAST.parent/"nes-window1391"
RTL=LAST/"fit02"
from capture_fps1391 import state
import test_fps1370 as bench, test_fps1380 as sender
from test_fps1372 import spi
from plan_cart1106 import fields
from unittest.mock import patch
import json
cases=((1823,1825,1827),)
def measure(root,task):
    import sys
    if task=="gate":
        from gate_fps1391 import test
        return test(root)
    keys=sys.argv[3:]
    if task=='pins':
        bench.state=state
        for k in keys:
            if not (root/'wide1'/(k+'-vsim.log')).exists():
                bench.sample(root,k,1)
    def parts(k):return fields(k,OUT=root/'wide1',edition=1117)
    run=spi.run
    def active(name,board,top,tb,*a,**kw):
        tb=tb.replace("dut(1'b0,1'b0,1'b0,clk","dut(2'd0,1'b0,1'b0,1'b0,clk")
        return run(name,board,top,tb,*a,**kw)
    dst=root/keys[-1]
    dst.mkdir(exist_ok=True)
    with patch.object(spi,'run',active),patch.object(sender,'parts',parts),patch.object(sender,'RTL',RTL if task=='old' else root):
        sender.wire(dst,keys)

if __name__=="__main__":
    import sys
    measure(OUT/sys.argv[1],sys.argv[2])
