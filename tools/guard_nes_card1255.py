# SPDX-License-Identifier: MIT
"""Recheck ARM errors, ingress and SD menu on the final link."""
import json,shutil,sys
from pathlib import Path
from fat_nes_reuse1252 import ROOT as OLD,trial
import negative_nes_reuse1252 as neg
import guard_nes_rejoin1249 as prev
from irq_nes_rejoin1249 import check
from fat_nes_rejoin1249 import run
from loop_nes_rejoin1249 import run as loop

def main(out=OLD.parent/"nes-window1255"):
    link="link01"
    bus=out/"bus01"
    bus.mkdir(exist_ok=True)
    for name in ("feedback.txt","wire.txt"):
        shutil.copy(OLD/"bus01"/name,bus)
    elf=out/link/"candidate/image.elf"
    loop(elf,bus,out)
    for delay in (1000,10000):run(out,delay,link)
    prev.out=out
    prev.check(link)
    check(out,link)
    neg.ROOT=out
    neg.LINK=link
    expiry={k:neg.test(k) for k in ("header","page","short_page","new","table")}
    stops=[trial(elf,flag,bad,not bad) for flag,bad in [(16,False),(32,False),(16,True)]]
    (out/"guards.json").write_text(json.dumps(dict(expiry=expiry,stops=stops)))

if __name__=="__main__":main(*map(Path,sys.argv[1:]))
