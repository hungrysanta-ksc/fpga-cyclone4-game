# SPDX-License-Identifier: MIT
"""Match 1258 ARM startup and phase origin using the new receiver image."""
import os
from warm_nes_card1255 import run
from build_nes_tile1257 import optimize as early,Path,sys
from build_nes_tail1256 import optimize as prior
from build_nes_init1259 import optimize as init
from build_nes_wait1260 import optimize

if __name__=="__main__":
    root,mesen=map(Path,sys.argv[1:])
    # Host wall time only. Keep the NTSC origin and all device deadlines.
    os.environ.setdefault("NES_RESIDENCY_TIMEOUT","420")
    (root/"final").mkdir()
    run(root,mesen,profile_root=root.parent/"nes-window1258",
        transform=lambda b:optimize(init(early(prior(b)))))
