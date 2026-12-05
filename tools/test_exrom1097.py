"""Reuse the controlled CPU snapshots with the actual widened PPU and capture."""
from shutil import copyfile
from prepare_exrom1097 import BOARD,OUT
import test_exrom1095 as irq

if __name__=="__main__":
    original=irq.OUT
    irq.OUT=OUT/"irq"
    irq.OUT.mkdir(exist_ok=True)
    for name in irq.GAMES:
        copyfile(original/(name+".trace"),irq.OUT/(name+".trace"))
    irq.run(True,BOARD)
    for name in irq.GAMES:
        copyfile(irq.OUT/f"hold-{name}.log",OUT/f"hold-{name}.log")
