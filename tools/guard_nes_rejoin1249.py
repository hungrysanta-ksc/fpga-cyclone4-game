# SPDX-License-Identifier: MIT
"""Regression of both arrival modes, receipt guard and linked pin reservations."""
from bus_nes_rejoin1249 import P,Y
import guard_nes_resume1247 as guards
import test_nes_handoff1248 as hand
import continue_nes_handoff1248 as flow
from timing_nes_handoff1248 import arm,Reserved,collect,json
out=P/"nes-window1249"

def check():
    guards.check(out,"link02")
    for mode in ("crc","stale"):
        hand.trial(out/"link02/candidate/image.elf",None,mode=mode)
        print("rejected",mode)
    for ready in (True,False):
        flow.run(out,ready,"link02",Y/"bus02/feedback.txt")
        name=f"continuation{int(ready)}.json"
        assert (out/name).read_bytes()==(Y/name).read_bytes()
    base=arm.Stream
    reference=arm.ELF
    arm.Stream=lambda *args:(base if arm.ELF==reference else Reserved)(*args)
    try:collect(out,"link02",fixed_source=True)
    finally:arm.Stream=base
    (out/"idle.json").write_text(json.dumps(Reserved.idle))
    for name,v in json.loads((out/"link-pins.json").read_text()).items():
        ref=json.loads((Y/"link-pins.json").read_text())[name]
        diffs=[b-a for a,b in zip(ref["delta"],v["delta"],strict=True)]
        print(name,min(diffs),max(diffs))
if __name__=="__main__":check()
