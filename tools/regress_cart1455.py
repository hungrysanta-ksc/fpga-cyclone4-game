# SPDX-License-Identifier: MIT
"""Use 1454 as reference; keep the 1451 negative control for invalidation checks."""
from prepare_cart1455 import BASE,ARM,OUT,MODES
from unittest.mock import patch
import sys,json


def display():
    import package_cart1452 as test
    with patch.multiple(test,ARM=ARM,BASE=BASE,OUT=OUT):
        test.regress()
    import turn_jbr1448 as jbr
    with patch.multiple(jbr,ARM=ARM,BASE=BASE,OUT=OUT):
        jbr.main()


def lag():
    import lagbench1450 as lab
    with patch.multiple(lab,ARM=ARM,PREV=BASE,OUT=OUT):
        for scene in ('ladder','reentry','mixed','directed'):
            lab.test(scene)


def mixed():
    import retention_cart1452 as test
    with patch.object(test,'ARM',ARM):
        data=dict(m191=test.mixed(0x87,0x20000,2048),sh2u=test.mixed(0x8e,0x3b000,4096))
    (OUT/'mixed.json').write_text(json.dumps(data,indent=2))


def attack():
    import hit1452 as hit
    import replay_fps1432 as cpu
    pattern,pixels=hit.base.compare()
    p=cpu.fields('dqk',OUT=hit.base.ROOT/'live',edition=1338)
    frame=(p,pattern,pixels)
    alt=hit.clean(frame)
    result={}
    for build in BASE,ARM:
        for mode in MODES:
            data=hit.base.transfer(build,mode,[frame,alt,frame,frame,alt,alt])
            assert not any(v[-1] for e in data['events'] for v in e['late'])
            assert result.setdefault("before" if build==BASE else "after",data)==data
    assert result["before"]['report']['pixels_sha256']==result["after"]['report']['pixels_sha256']
    (OUT/'prior.json').write_text(json.dumps(result,indent=2))


if __name__=='__main__':
    for test in sys.argv[1:] or ['display','lag','mixed','attack']:
        dict(display=display,lag=lag,mixed=mixed,attack=attack)[test]()
        print('PASS',test,flush=True)
