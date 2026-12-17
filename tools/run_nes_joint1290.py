# SPDX-License-Identifier: MIT
"""1290. Use the checked 1289 receiver and the 1287 error injection harness."""
import sys
from unittest.mock import patch
import run_nes_joint1287 as base
from stage_nes_joint1289 import ROOT as PREV
from stage_nes_joint1290 import ROOT

if __name__=='__main__':
    with patch.object(base,'ROOT',ROOT),patch.object(base,'PREV',PREV),patch.object(base,'GATE','budget1289'):
        base.main(*sys.argv[1:4])
