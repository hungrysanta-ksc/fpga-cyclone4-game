# SPDX-License-Identifier: MIT
"""Additional no-input PC samples around the recurring Star Soldier stalls."""
import sys
from unittest.mock import patch
import sequence_fps1427 as seq
from prepare_fps1428 import PROBES

OUT=PROBES/'nes-window1429'
SERIES=OUT/'series'
WRAPS=((1038,1086),(1976,2024),(2216,2264),(2456,2504))


def extra():
    return patch.multiple(seq,OUT=SERIES,WINDOWS=WRAPS)


if __name__=='__main__':
    with extra():
        if 'collect' in sys.argv:
            seq.collect()
        for a,b in WRAPS:
            for k in range(a,b):
                assert seq.pixels(k)==57344
            print('PASS',a,b,flush=True)
