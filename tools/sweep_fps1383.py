# SPDX-License-Identifier: MIT
"""Same D1 blocks, ROM schedule, E0 cadence and consumer for every word policy."""
from arm_fps1383 import OUT,sys
from flow_fps1380 import main
from itertools import product
from concurrent.futures import ProcessPoolExecutor

def job(args):
    trial,mode,end,ready=args
    main(OUT/trial,mode,end,16000,ready,0)

if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(job,product(sys.argv[1].split(','),sys.argv[2:] or ['debug','release'],
                                  (1470,-1470,2910,2970,-2970,3000),(0,8000,10000,14000))))
