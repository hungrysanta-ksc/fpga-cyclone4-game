# SPDX-License-Identifier: MIT
"""Run both previous defensive-hit receiver replays after widening the scroll guard."""
import receiver_hit1453 as receiver
from prepare_cart1454 import OUT
import sys

if __name__=='__main__':
    receiver.ROOT=OUT
    for scene in ('poses','flat'):
        receiver.run('candidate',scene+sys.argv[1],scene)
