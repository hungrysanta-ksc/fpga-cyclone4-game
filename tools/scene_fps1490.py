# SPDX-License-Identifier: MIT
"""Slot 4 right+B pin captures and display input for both MMC3 profiles."""
from pathlib import Path
from shutil import copytree
from unittest.mock import patch
import rtl_fps1479 as rtl
import check_fps1479 as chk
OUT=rtl.OUT.parent/'nes-window1490'
cases={k:(crc,1,cart) for k,(crc,_,cart) in rtl.cases.items()}
def source(k):return OUT.parent/'nes-window1481'/k/'debugFit/inputs'
def scenes(k):
    if k=='v47':
        from check_fps1480 import frames
        return frames('next')
    with patch.multiple(chk,OUT=OUT,cases=cases):return chk.frames_for(k,'active')
if __name__=='__main__':
    with patch.multiple(rtl,OUT=OUT,cases=cases,inherited=source):
        for k in cases:
            if not (OUT/('pins-'+k)/'idle11-pins.txt').exists():rtl.capture(k,4,12,130)
            copytree(source(k),OUT/'active'/k,dirs_exist_ok=True)
            rtl.replay(k,12,'active')
