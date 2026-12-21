# SPDX-License-Identifier: MIT
"""Mesen gameplay snapshots or retained NMI pairs from 1311."""
from prepare_boards1354 import OUT, PROBES
import play_cart1142 as z
import play_cart1144 as fcg
import shutil

CAP=OUT/'captures'
GAMES={**fcg.GAMES,'z3':z.GAMES['z3']}
CARTS={**fcg.CARTS,'b16e':z.CARTS['b16e']}
rom=fcg.rom

if __name__=='__main__':
    CAP.mkdir(parents=True,exist_ok=True)
    z.OUT=z.ref.ROOT=CAP
    z.play('z3',3450)
    z.OUT=z.ref.ROOT=CAP/'battle'
    z.OUT.mkdir(exist_ok=True)
    z.play('z3',1800)
    for key in fcg.GAMES:
        for sub in ('','following'):
            for ext in ('.trace','.png'):
                f=PROBES/'nes-window1311/captures'/sub/(key+'16'+ext)
                shutil.copyfile(f,CAP/sub/f.name)
