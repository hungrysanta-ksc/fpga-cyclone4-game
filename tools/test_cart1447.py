# SPDX-License-Identifier: MIT
"""Run with the project FLOAT wrapper."""
import sys
from unittest.mock import patch
import test_cart1446 as src
from prepare_cart1446 import OUT as BASE
OUT=BASE.parent/'nes-window1447'
def run(case):
    if case.startswith('lag-'):
        import test_lag1447
        return test_lag1447.run(case.split('-')[1])
    group,k,side=case.split('-')
    assert group in ('slot','new') and k=='lag'
    seq,state=src.slot(k,side)
    print('slot',k,seq,len(state),flush=True)
    with patch.object(src,'OUT',OUT):
        src.pins(k,k+side+('-new' if group=='new' else ''),state,(OUT if group=='new' else BASE)/k/k)
if __name__=='__main__':
    for case in sys.argv[1:]:
        run(case)
        print('PASS',case,flush=True)
