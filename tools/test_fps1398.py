# SPDX-License-Identifier: MIT
from prepare_fps1398 import *
from unittest.mock import patch
import test_fps1391 as bench
import capture_fps1373 as early, capture_fps1393 as later
def state(k):
    return (early if int(k[1:])<1000 else later).state(k)
if __name__=='__main__':
    root=OUT/sys.argv[1]
    if 'gate' in sys.argv:
        from lead_fps1398 import check
        check(root)
        sys.exit(0)
    if not (root/TREE).exists():shutil.copytree(RTL/TREE,root/TREE)
    for keys in (['u844','u849','u855'],['u1579','u1583','u1588'],['u844','u849','u851'],['u1579','u1583','u1585']):
        pins=root/'wide1'
        pins.mkdir(exist_ok=True)
        for k in keys[:2]:
            name='replay-1117-'+k+'-vsim.log'
            shutil.copyfile(OUT.parent/'nes-window1393/bus/wide1'/name,pins/name)
            (pins/(k+'-vsim.log')).touch()
        with patch.object(bench,'state',state),patch.object(sys,'argv',['test',root.name,'pins',*keys]):
            bench.measure(root,'pins')
