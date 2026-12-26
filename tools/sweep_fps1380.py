# SPDX-License-Identifier: MIT
from concurrent.futures import ProcessPoolExecutor
from flow_fps1380 import main,sys
from itertools import product

def job(args):
    name,mode,end,ready=args
    main(name,mode,end,16000,ready,0)
if __name__=='__main__':
    names=sys.argv[1].split(',')
    scenes=map(int,sys.argv[2].split(','))
    ready=map(int,sys.argv[3].split(','))
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(job, product(names,sys.argv[4:],scenes,ready)))
