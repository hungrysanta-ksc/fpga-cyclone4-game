# SPDX-License-Identifier: MIT
"""Replay three to eighteen finalized rows around tile submission on M5U."""
import lead_fps1433 as lead
from prepare_fps1434 import RTL, TREE, OUT


if __name__=='__main__':
    lead.OUT=OUT
    assert (RTL/TREE/'sink-program.hex').read_bytes()==lead.column.PROGRAM.read_bytes()
    for n in (9,12,15,18):
        for first in (False,True):
            lead.CASES['left'+str(n)+('_before_tile' if first else '')]=12,n,first
    lead.main('lead-test01')
