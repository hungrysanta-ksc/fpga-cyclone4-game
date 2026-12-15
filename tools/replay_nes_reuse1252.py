# SPDX-License-Identifier: MIT
"""Use linked FatFs RUN costs for both epochs and restore the fixed warm origin."""
import sys,tempfile,shutil,runpy
from pathlib import Path
from fat_nes_reuse1252 import ROOT,LINK,OLD
from schedule_nes_overlap1251 import chain,schedule,W
from warm_nes_overlap1251 import timing,prev,hand

def run(dest,mesen):
    dest.mkdir()
    for mode in ("ref","fast"):
        for lead in (6,24):
            with tempfile.TemporaryDirectory() as tmp:
                wd=Path(tmp)/str(lead)
                try:chain(W/"cpu07",wd,mesen,lead,schedule(lead,mode,ROOT,ROOT/"fat02"))
                finally:shutil.copytree(wd,dest/f"{mode}-{lead}")

if __name__=="__main__":
    dest,mesen=map(Path,sys.argv[1:3])
    run(dest,mesen)
    (ROOT/"final").mkdir(exist_ok=True)
    hand.trial(ROOT/LINK/"candidate/image.elf",ROOT/"final"/"warm",ROOT.parent/"nes-window1248/bus02/feedback.txt")
    for name in ("receipts.bin","arrivals.tsv","wire.txt"):
        assert (ROOT/"final"/"warm"/name).read_bytes()==(OLD/"warm"/name).read_bytes()
    original=prev.migration
    prev.migration=lambda stream:original(stream,lambda script:timing(script,ROOT,ROOT/"final"))
    sys.argv[1]=str(ROOT/"final"/"keys01")
    runpy.run_module("replay_nes_handoff1248",run_name="__main__")
