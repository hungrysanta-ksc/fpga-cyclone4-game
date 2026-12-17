# SPDX-License-Identifier: MIT
"""Repeat the direct run with the fitted recovery image and the same ARM timing."""
from warm_nes_card1255 import run
from replay_nes_tile1257 import OLD,optimize,Path,sys
from build_nes_tail1256 import optimize as prior

if __name__=="__main__":
    root,mesen=map(Path,sys.argv[1:])
    (root/"final").mkdir()
    run(root,mesen,profile_root=OLD,transform=lambda b:optimize(prior(b)))
