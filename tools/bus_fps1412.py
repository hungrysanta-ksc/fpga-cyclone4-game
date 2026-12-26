# SPDX-License-Identifier: MIT
"""Record the zero-input 30–31 second samples through the same mxr SPI sender."""
import sys,shutil
from unittest.mock import patch
from prepare_fps1407 import RTL,TREE
from capture_fps1412 import state, OUT
from capture_fps1387 import state as reference
import test_fps1391 as bench

if __name__=='__main__':
    root=OUT/'return'
    if not (root/TREE).exists():shutil.copytree(RTL/TREE,root/TREE)
    wide=root/'wide1'
    wide.mkdir(exist_ok=True)
    for k in ['u1858','u1860','u1862']:
        assert state(k)==reference(k)
        for suffix in ['pins.txt','slots.txt','vsim.log']:
            name=k+'-'+suffix
            shutil.copyfile(OUT.parent/'nes-window1387/fit02/wide1'/name,wide/name)
        name='replay-1117-'+k+'-vsim.log'
        shutil.copyfile(OUT.parent/'nes-window1387/fit02/wide1'/name,wide/name)
    keys=sys.argv[1:] or ['u1856','u1858','u1860','u1862','u1864','u1866','u1874','u1876','u1878']
    with patch.object(bench,'state',state),patch.object(sys,'argv',['test','return','pins',*keys]):
        bench.measure(root,'pins')
