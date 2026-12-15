# SPDX-License-Identifier: MIT
"""Replay the new ARM warm-up against the unchanged 1257 receiver and fixed field 86."""
from warm_nes_card1255 import run
from replay_nes_tile1257 import optimize,Path,sys
from build_nes_tail1256 import optimize as prior

if __name__=="__main__":
    root,mesen=map(Path,sys.argv[1:])
    (root/"final").mkdir()
    run(root,mesen,transform=lambda b:optimize(prior(b)))
