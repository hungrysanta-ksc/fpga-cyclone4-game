# SPDX-License-Identifier: MIT
"""Build RLE from matching final fit sources and test both programmers."""
import sys
from unittest.mock import patch
import image_cart1413 as fitted
import bubble_cart1424 as bubble
from arm_cart1424 import OUT

ARM=OUT/'arm06'
TRIALS=dict(mn4='mn04',jh='jh01',v73='cv01',cs1='bubble/primary')

def image(tree):
    if tree=='cs1':
        return bubble.image(ARM.resolve())
    check=fitted.check_sram
    def pins(key,fit,result):
        # These two ROM-only images tie off the four external SRAM ports.
        return check('v26' if key in ('mn4','jh') else key,fit,result)
    with patch.multiple(fitted,OUT=OUT,TRIALS=TRIALS,check_sram=pins):
        return fitted.image(tree,TRIALS[tree],ARM)

if __name__=='__main__':
    for name in sys.argv[1:] or TRIALS:image(name)
