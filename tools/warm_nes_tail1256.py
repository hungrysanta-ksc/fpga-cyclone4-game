# SPDX-License-Identifier: MIT
"""Replay the same link, CMD17 costs, capture origin and both phases."""
from warm_nes_card1255 import run
from replay_nes_tail1256 import OLD,optimize,Path,sys

if __name__=="__main__":
    root,mesen=map(Path,sys.argv[1:])
    (root/"final").mkdir()
    run(root,mesen,profile_root=OLD,transform=optimize)
