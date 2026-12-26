# SPDX-License-Identifier: MIT
"""Read unassisted late scenes through the unchanged board SPI sender."""
from capture_fps1383 import OUT, state
from arm_fps1380 import RTL,TREE,shutil
import capture_fps1373 as intro, test_fps1370 as bench, test_fps1380 as sender
from plan_cart1106 import fields
from unittest.mock import patch
import sys
groups={3327:(3323,3325,3327),3359:(3355,3357,3359),1447:(1443,1445,1447),849:(843,845,849)}
def saved(k):return (intro.state if int(k[1:])<1000 else state)(k)
def parts(k):return fields(k,OUT=OUT/'pins/wide1',edition=1117)
if __name__=='__main__':
    root=OUT/'pins'
    root.mkdir(exist_ok=True)
    if not (root/TREE).exists():shutil.copytree(RTL/TREE,root/TREE)
    bench.state=saved
    for end in map(int,sys.argv[1:]):
        keys=['u'+str(i) for i in groups[end]]
        for k in keys:
            if not (root/'wide1'/('replay-1117-'+k+'-vsim.log')).exists():
                bench.sample(root,k,1)
            parts(k)
        dest=OUT/('wire'+str(end))
        dest.mkdir(exist_ok=True)
        with patch.object(sender,'parts',parts):sender.wire(dest,keys)
