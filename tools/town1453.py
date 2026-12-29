# SPDX-License-Identifier: MIT
"""Same scripted Korean Just Breed walk as 1452, at an upward tile crossing.

With the original 1452 slot and capture prerequisites:
- Run town1453.py and run town1453_rtl.ps1 under the existing FLOAT wrapper.
- Run town1453_arm.py PROFILE AXIS for base then candidate, up and left.
- Run town1453_stride.py PROFILE and town1453_fold.py PROFILE for base then candidate.
The horizontal direction reuses the 1452 captures at frames 147..150.
No raw states, media or FPGA traces are stored in the checkout."""
from town1452 import OUT as OLD
from unittest.mock import patch
import town1452_scene as scene
import sys

OUT=OLD.parents[1]/'nes-window1453/town'
START=102
LENGTH=5

if __name__=='__main__':
    with patch.object(scene,'OUT',OUT):
        for n in map(int,sys.argv[1:] or range(START,START+LENGTH+1)):
            scene.run(n)
