# SPDX-License-Identifier: MIT
"""Match both boards against the sources analyzed by Quartus and the prior build."""
from unittest.mock import patch
from board_cart1426 import TRIALS, PRIOR, OUT
from arm_cart1426 import ARM
from package_boards1362 import inputs
from package_boards1320 import ports, paths
from package_boards1311 import image
import image_cart1413 as jh


def check(tree):
    old, new = TRIALS[tree]
    base, final = PRIOR/old, OUT/new
    src, prev = inputs(final/tree), inputs(base/tree)
    assert src==inputs(final/'fit/inputs') and src.keys()==prev.keys()
    changes = {p for p in src if src[p]!=prev[p]}
    if tree=='m36':
        assert changes=={'rtl/nes.v'}
        assert ports(final/'fit')==ports(base/'fit') and paths(final/'fit')==paths(base/'fit')
        return image(ARM.resolve(),final,tree=tree,filename='nes-m36.bi3')
    assert changes=={'sink-program.hex','nes_native_raster181.sv','nes_native_frame201.sv','nes_native_compact181.sv'}
    check_sram=jh.check_sram

    def inactive(name, fit, result):
        assert name=='jh'
        check_sram('v26',fit,result)

    with patch.multiple(jh, OUT=final.parent, TRIALS={tree:final.name},check_sram=inactive):
        return jh.image(tree,final.name,ARM.resolve())


if __name__=='__main__':
    for tree in TRIALS:
        print(tree,check(tree),flush=True)
