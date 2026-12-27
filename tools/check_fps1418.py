# SPDX-License-Identifier: MIT
"""Apply the 1414 AXD and nes8 matrix to the new links."""
import check_fps1414 as prev
from prepare_fps1418 import ARM, OUT
from concurrent.futures import ProcessPoolExecutor
import sys

def check(key):
    prev.ARM,prev.OUT=ARM,OUT
    from functools import partial
    from unittest.mock import patch
    with patch.object(prev,"state",partial(prev.state,expect_sync=True)):
        prev.check(key)

if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(check,sys.argv[1:] or ['debug','release','routes',*prev.GAMES]))
