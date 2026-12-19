# SPDX-License-Identifier: MIT
"""Regression against both linked profiles and saved games of the first shared board."""
import sys
from check_boards1329 import check,saves,menu
from prepare_boards1330 import BASE,OUT,TREE,PROBES

if __name__=='__main__':
    root=OUT/sys.argv[1]
    for task in sys.argv[2:] or ['check','saves','menu']:
        if task=='check':check(root,edition=1330,baseline=BASE,replaces=False)
        elif task=='saves':saves(root,baseline=BASE)
        elif task=='menu':menu(root,[TREE],settle=True,client_root=PROBES)
        else:raise ValueError(task)
