# SPDX-License-Identifier: MIT
"""Apply the 1414 AXD and nes8 matrix to the new links."""
import check_fps1414 as prev
from prepare_fps1415 import ARM, OUT
from concurrent.futures import ProcessPoolExecutor
import sys

def check(key):
    prev.ARM,prev.OUT=ARM,OUT
    prev.check(key)

if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(check,sys.argv[1:] or ['debug','release','routes',*prev.GAMES]))
