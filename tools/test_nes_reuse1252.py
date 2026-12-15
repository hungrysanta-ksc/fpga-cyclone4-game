# SPDX-License-Identifier: MIT
"""Drive SPI at the instruction gaps observed in linked native_frames222."""
import json,sys,shutil
from pathlib import Path
import test_nes_overlap1251 as previous
from fat_nes_reuse1252 import ROOT
from test_nes_overlap1251 import game,split,epoch

def jobs(key):
    data=json.loads((ROOT/f"fat02/{key}/trace970.json").read_text())
    prior=None
    for g,op,n,clock in data:
        if g!=970:break
        yield (g,op,n,clock-prior if prior else 0)
        prior=clock

if __name__=="__main__":
    values=list(jobs("fast"))
    assert values==list(jobs("ref"))
    folder=ROOT/"arm01"
    folder.mkdir(exist_ok=True)
    with (folder/"host.txt").open("w") as out:
        for row in values:print(*row,file=out)
    previous.ROOT=ROOT
    split.align=True
    game.bootstrap=split.shifted
    game.SV+=["nes_native_mailbox165.sv","nes_native_export203.sv","nes_native_queue1191.sv",
              "nes_sram1211.sv","nes_native_capture201.sv","nes_capture_lease201.sv",
              "nes_native_spi165.sv","nes_input_times1035.sv"]
    game.bench=previous.bench
    game.physical=previous.inputs
    if not (ROOT/"state02").exists():shutil.copytree(epoch.W/"state02",ROOT/"state02")
    game.run(*map(Path,sys.argv[1:5]))
