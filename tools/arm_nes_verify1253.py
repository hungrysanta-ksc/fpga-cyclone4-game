# SPDX-License-Identifier: MIT
"""Recheck the same ARM image and compare packet receipts across the new ROM."""
import sys,json
from pathlib import Path
from fat_nes_reuse1252 import ROOT,LINK,run,trial
from negative_nes_reuse1252 import test

def arm(dest):
    dest.mkdir()
    elf=ROOT/LINK/"candidate/image.elf"
    results=run("fast",elf,dest)
    assert json.loads(json.dumps(results))==json.loads((ROOT/"fat02/fat.json").read_text())["fast"]
    for name in ("970/cycles","972/cycles","trace970","trace972"):
        f=Path("fast")/(name+".json")
        assert (dest/f).read_bytes()==(ROOT/"fat02"/f).read_bytes()
    (dest/"run.json").write_text(json.dumps(results,indent=2))
    stops=[trial(elf,flag,bad,not bad) for flag,bad in [(16,False),(32,False),(16,True)]]
    assert stops==json.loads((ROOT/"fat02/fat.json").read_text())["stop"]
    (dest/"stop.json").write_text(json.dumps(stops))
    faults={k:test(k) for k in ("header","page","short_page","new","table")}
    (dest/"negative.json").write_text(json.dumps(faults))
    assert faults==json.loads((ROOT/"negative.json").read_text())
    print("PASS1253 ARM",flush=True)

if __name__=="__main__":
    arm(Path(sys.argv[1]))
