# SPDX-License-Identifier: MIT
"""Vary the step through captured input. Synthetic frame skips, not a controller trace."""
import random
from stage_nes_slots1301 import FINAL, ROOT, BOARD as base
from run_nes_slots1300 import run
from run_nes_joint1281 import test
from unittest.mock import patch
from collections import defaultdict
ROOT.mkdir(exist_ok=True)

def packets(seed):
    stream=defaultdict(list)
    for line in test.D1.read_text().splitlines():
        f,i,d=line.split()
        stream[int(f)].append(bytes.fromhex(d))
    rng=random.Random(seed)
    text=[]
    f=905
    for g in range(1,72):
        if g>1:
            f+=rng.choice([0,1,1,2,2,3,4] if seed%2 else [1,1,2,2,2,2,3])
            if f>975:f=905
        for i,raw in enumerate(stream[f]):
            b=bytearray(raw)
            pos=0
            while pos<len(b):
                index=int.from_bytes(b[pos:pos+2],'big')
                assert int.from_bytes(b[pos+2:pos+4],'big')==f-904,(pos,f,i,index)
                b[pos+2:pos+4]=g.to_bytes(2,'big')
                if index==65535:break
                pos+=4+(8 if index>>12==1 else [2,1,7,5,7,1,2,8][index>>13])
            text.append(f'{904+g} {i} {b.hex()}')
    out=ROOT/f'skip{seed}.hex'
    out.write_text('\n'.join(text))
    return out

def replay(src,mode,seed,folder):
    stream=packets(seed)
    orig=run.base.runtime.main
    def route(name,*args):
        return orig(folder,*args)
    original=test.Bus.plan
    e9=[]
    def observe(self,tx,t):
        e9.append(f'{self.generation} {tx.hex()}')
        return original(self,tx,t)
    run.ROOT=src
    try:
        with patch.object(run.base.runtime,'main',route),patch.object(test,'D1',stream),patch.object(test.Bus,'plan',observe):
            run.main('sense_column',mode,'stage')
    finally:
        (ROOT/f'{src.name}-{mode}-{folder}-e9.txt').write_text('\n'.join(e9))
if __name__=='__main__':
    import sys
    candidate,mode,seed=sys.argv[1:]
    seed=int(seed)
    assert candidate in ('before','after') and mode in ('debug','release')
    assert seed in range(1,5)
    if candidate=='after':
        replay(FINAL,mode,seed,f'skip{seed}')
    else:
        assert seed!=2
        try:
            replay(base/'final',mode,seed,f'reject{seed}')
        except AssertionError as failure:
            cause,g,wire=failure.args[0]
            assert cause=='nonfinal END' and g=={1:22,3:25,4:26}[seed]
            assert bytes.fromhex(wire)[-10:-4]==bytes([131,g,0,130,g,0])
            print('PASS rejected malformed END',g)
        else:
            raise AssertionError('missed malformed E9')
