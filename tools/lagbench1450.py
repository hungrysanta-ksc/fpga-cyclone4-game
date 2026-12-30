# SPDX-License-Identifier: MIT
"""Same restored LAG scene and receiver, comparing 1448, 1449 and 1450."""
import sys, shutil
from unittest.mock import patch
import test_lag1449 as arm
import time_lag1449 as timing
from prepare_cart1450 import OUT, ARM, BASE, PREV


def test(case):
    args=['lag','--equivalent','--candidate',str(ARM),'--second',str(PREV)]
    if case=='board-0xc6':
        # This receiver requires a wide CHR-ROM stream. Replay its own
        # saved scene, with a turn and direct columns on both banks.
        import turn_jbr1448 as jbr
        with patch.multiple(jbr,ARM=ARM,BASE=BASE,OUT=OUT):
            return jbr.main()
    if case.startswith('board-'):
        args+=['--board',case.split('-')[1],'--reentry']
    elif case!='directed':
        args+=['--'+case]
    with patch.object(sys,'argv',args),patch.object(arm,'DEST',OUT/'lag-tests'):
        arm.main()


def time(case):
    def target(k):
        return {'ref':BASE,'weave':PREV,'trial':ARM}[k.removesuffix('_spi')]
    with patch.object(timing,'OUT',OUT),patch.object(timing,'target',target):
        for name in (case,case+'_q9'):
            root=OUT/'consumer'/name
            root.mkdir(parents=True,exist_ok=True)
            for k in ['ref','weave']:
                for f in (PREV.parent/'consumer'/name).glob(f'{name}-{k}_spi-*.json'):
                    shutil.copyfile(f,root/f.name)
            for hold in ([4000,*range(8000,28000,1000)] if case=='reentry' else [11000,19000,24000,27000]):
                for k in ('ref','weave','trial'):
                    timing.run((name,k,hold))

if __name__=='__main__':
    for scene in sys.argv[2:]:
        {'test':test,'time':time}[sys.argv[1]](scene)
