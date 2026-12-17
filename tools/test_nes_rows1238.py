# SPDX-License-Identifier: MIT
"""Same E1/credit budget as 1236. Later SPI calls follow the linked receiver."""
import sys
from pathlib import Path
import test_nes_stream1236 as prior
from arm_nes_rows1238 import ROOT,predict


if __name__=="__main__":
    tb=prior.tb
    if "--guards" in sys.argv:
        tb.rows.guards(*map(Path,sys.argv[1:4]),prefix=216)
        sys.exit(0)
    tb.ROOT=ROOT
    tb.ELF=prior.prior.prior.block.prior.parent.ELF
    prior.issue=predict
    tb.inputs=prior.inputs
    tb.run()
