# SPDX-License-Identifier: MIT
"""Fixed 1248 capture origin. Only the initial cold CPU waits may change."""
import sys,re,runpy,json,math
from schedule_nes_overlap1251 import ROOT,replace,HZ,pressure,clocked
import return_nes_resume1247 as prev
import test_nes_handoff1248 as hand

def timing(script,root=ROOT,profiles=ROOT):
    costs=json.loads((profiles/"warm/cycles.json").read_text())[:97]
    lag=[math.ceil(HZ*((n+40)*8/2625000+ins*3/84000000)) for n,ins in costs]
    assert costs[0][0]==costs[48][0]==31 and len(lag)==97
    # Conservative additional allowance. Do not subtract the input CPU cost
    # on 905/906 because the profile uses different captured pages.
    for j in (0,48):
        lag[j]+=357368+max(pressure(p,root)["input_ticks"] for p in (6,24))+8192
    script,n=re.subn(r"local lag=\{[^}]+\}","local lag={"+",".join(map(str,lag))+"}",script)
    assert n==1
    return clocked(script,start="0")

if __name__=="__main__":
    ref=ROOT.parent/"nes-window1248"
    if not (ROOT/"warm").exists():
        hand.trial(ROOT/"link02/candidate/image.elf",ROOT/"warm",ref/"bus02/feedback.txt")
    for name in ("receipts.bin","arrivals.tsv","wire.txt"):
        assert (ROOT/"warm"/name).read_bytes()==(ref/"test08"/name).read_bytes()
    original=prev.migration
    prev.migration=lambda stream:original(stream,timing)
    runpy.run_module("replay_nes_handoff1248",run_name="__main__")
