"""Reuse the controlled CPU snapshots with the actual widened PPU and capture."""
from shutil import copyfile
from prepare_exrom1096 import BOARD,OUT
import test_exrom1095 as irq

if __name__=="__main__":
    for name in irq.GAMES:
        copyfile(irq.OUT/(name+".trace"),OUT/(name+".trace"))
    irq.OUT=OUT
    irq.run(True,BOARD)
