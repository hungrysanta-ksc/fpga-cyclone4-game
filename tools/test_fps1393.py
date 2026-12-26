# SPDX-License-Identifier: MIT
from prepare_fps1393 import *
from unittest.mock import patch
import test_fps1391 as bench
from capture_fps1393 import state

if __name__=='__main__':
    root=OUT/sys.argv[1]
    if not (root/TREE).exists():shutil.copytree(RTL/TREE,root/TREE)
    pins=root/'wide1'
    pins.mkdir(exist_ok=True)
    if not (pins/TREE).exists():shutil.copytree(RTL/TREE,pins/TREE)
    for keys in (['u844','u849'],['u1579','u1583']):
        if keys[0]=='u844':
            for k in keys:
                for suffix in ('-vsim.log',):
                    name='replay-1117-'+k+suffix
                    shutil.copyfile(OUT.parent/'nes-window1373/trial01/wide1'/name,pins/name)
            shutil.copyfile(OUT.parent/'nes-window1373/trial01/wide1/u849-slots.txt',pins/'u849-slots.txt')
            shutil.copyfile(OUT.parent/'nes-window1373/trial01/wide1/u849-vsim.log',pins/'u849-vsim.log')
        with patch.object(bench,'state',state),patch.object(sys,'argv',['test',root.name,'pins',*keys]):
            bench.measure(root,'new' if keys[0]=='u844' else 'pins')
