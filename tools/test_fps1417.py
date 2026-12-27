# SPDX-License-Identifier: MIT
"""Use unchanged AXD hardware and the same no-input trace for all trials."""
import sys,shutil
from unittest.mock import patch
import capture_fps1415 as src
import prepare_fps1415
from prepare_fps1416 import FINAL as RTL,OUT as LAST,TREE
from capture_fps1417 import CAP

OUT=LAST.parent/'nes-window1417'
if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    if not (OUT/TREE).exists(): shutil.copytree(RTL/TREE,OUT/TREE)
    with patch.object(prepare_fps1415,'BOARD',OUT),patch.object(src,'CAP',CAP):
        for k in sys.argv[1:]:
            src.primary(k)
