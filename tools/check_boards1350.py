# SPDX-License-Identifier: MIT
import sys
from test_boards1350 import OUT,TREE,PRIOR,slot
from check_boards1349 import check,geometry,menu,state,PROBES
from recent_boards1332 import test
from check_cart_stage1057 import long_run,reset_exit
import check_cart_stage1057 as stage
import json


def checks(arm,core):
    check(arm,edition=1350,baseline=PRIOR/'arm01',retired=set())
    geometry(arm)
    for mode in ('debug','release'):
        for a,b in ((arm,PRIOR/'arm01'),(PRIOR/'arm01',arm)):
            assert state(0xa2,0x1f590c8c,0x80000,len(slot()),a,8192,mode,has_battery=False,
                         gameplay=slot(),restore_root=b,other_cart=(0xb3,0x40000))==slot()
        print('slot',mode,flush=True)
    report={m:test(arm/m/'link/src',m) for m in ('debug','release')}
    (arm/'recent.json').write_text(json.dumps(report,indent=2))
    stage.OUT=arm
    long_run()
    reset_exit(direct_gpio=True)
    menu(core,[TREE],settle=True,client_root=PROBES)
    print('PASS SD checks',flush=True)


if __name__=='__main__':checks(*(OUT/s for s in sys.argv[1:3]))
