# SPDX-License-Identifier: MIT
"""Run the two-phase and recovery suite on the SD candidate."""
import sys
import run_nes_slots1299 as run
from stage_nes_slots1300 import FINAL, ROOT

if __name__ == '__main__':
    run.ROOT = FINAL
    # Keep the 1160 client fixtures in probes/, one level above the edition.
    menu = run.checks.menu
    def client(*args, **kwargs):
        kwargs["client_root"] = ROOT.parent
        return menu(*args, **kwargs)
    run.checks.menu = client
    run.main(*sys.argv[1:])
