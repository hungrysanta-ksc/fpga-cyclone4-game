# SPDX-License-Identifier: MIT
"""Recheck the full link, FatFs + IRQ stack and direct reservations."""
import shutil
import guard_nes_rejoin1249 as prev
from fat_nes_rejoin1249 import run
from irq_nes_rejoin1249 import check
from loop_nes_rejoin1249 import run as loop
from fat_nes_reuse1252 import ROOT,LINK
from profile_nes_overlap1251 import W

if __name__=="__main__":
    bus=ROOT/"bus01"
    bus.mkdir(exist_ok=True)
    for name in ("feedback.txt","wire.txt"):
        shutil.copy(W.parent/"nes-window1249/bus01"/name,bus)
    loop(ROOT/LINK/"candidate/image.elf",bus,ROOT)
    for delay in (1000,10000):run(ROOT,delay,LINK)
    prev.out=ROOT
    prev.check(LINK)
    check(ROOT,LINK)
