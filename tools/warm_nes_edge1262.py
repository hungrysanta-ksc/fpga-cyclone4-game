# SPDX-License-Identifier: MIT
"""Match 1258 ARM startup and phase origin using the new receiver image."""
import os
from build_nes_edge1262 import optimize as edge
import warm_nes_card1255 as warm
from replay_nes_status1261 import snapshot,optimize as status
from build_nes_tile1257 import optimize as early,Path,sys
from build_nes_tail1256 import optimize as prior
from build_nes_init1259 import optimize as init
from build_nes_wait1260 import optimize

if __name__=="__main__":
    root,mesen=map(Path,sys.argv[1:])
    # Host wall time only. Keep the NTSC origin and all device deadlines.
    os.environ.setdefault("NES_RESIDENCY_TIMEOUT","420")
    (root/"final").mkdir()
    clocked=warm.clocked
    warm.clocked=lambda s,**kwargs:snapshot(clocked(s,**kwargs))
    warm.run(root,mesen,profile_root=Path("../probes/nes-window1258"),
        transform=lambda b:edge(status(optimize(init(early(prior(b)))))))
