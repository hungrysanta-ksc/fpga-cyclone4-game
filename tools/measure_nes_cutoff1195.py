# SPDX-License-Identifier: MIT
"""Measure the 975 receiver cutoff with its first 68 screen executions held exact."""
import argparse
from contextlib import nullcontext
import json
from pathlib import Path
from types import SimpleNamespace

from replay_nes_lease1185 import run
from report_nes_lease1185 import BLANK, digest, rows

# Only the time when checked work and its tiles are ready changes. All 65816
# polls, consumer checks, DMA and PPU writes still execute in the normal ROM.
CALENDAR = """
local base = ...
local config = assert(loadfile(base.."calendar.lua"))()
local sample = assert(loadfile(base.."sample.lua"))()
local function ignore() end
return {
 receive=function(g, beam)
  local r=assert(sample[g])
  assert(beam==r[1], "different receiver entry before final display")
  return r[2],r[3]-config.frames[g].old_input
 end,
 map_return=ignore,output_return=ignore,retire=ignore
}
"""


def frozen(wd, dst, args):
    original = rows(args.reference / dst.name / "input-calendar")
    delta = args.advance[int(dst.name[-1]) - 1]
    table = []
    for r in original:
        gen, entry, release = r[0], r[1], r[4]
        checked, front = r[14], r[13]
        if gen == 975:
            front -= delta
            checked -= delta
            assert front >= release
        table.append(f"[{gen}]={{{entry},{checked},{front}}}")
    (wd / "sample.lua").write_text("return {" + ",".join(table) + "}")
    (wd / "input_calendar.lua").write_text(CALENDAR)
    return nullcontext()


def sample(base, reference, series, mesen, advances, compact_list=False):
    target = base / ("advance-%d-%d" % tuple(advances))
    if not target.exists():
        run(SimpleNamespace(out=target, reference=reference, scan=series, mesen=mesen,
                advance=advances, dispatch=frozen, arm_input=True, overlap=True, admission="banked",
                input_returns=series/"returns0.txt", capture_profile=series/"capture-ready0.txt",
                fixed_captures=reference, pair_dir=None, reentry_clocks=1080, direct=True,
                scatter=True, dma_trace=True, row_ticks=True, reuse_channel=True, group_blank=True,
                cart_ticks=1, mode="ok", boot_lead_only=True, poll_trace=True, visible_budget=True, palette=False,
                compact_list=compact_list))
    result = []
    for phase in ("phase1", "phase2"):
        old = rows(reference / phase / "events")
        new = rows(target / phase / "events")
        assert len(old)==len(new)==69 and old[:-1]==new[:-1] and new[-1][0]==975
        if advances[int(phase[-1])-1]==0:
            assert old==new
        for name in ("dma-events", "packets", "ready-events"):
            def prefix(path):
                return [line for line in path.read_bytes().splitlines() if int(line.split()[0]) < 975]
            assert prefix(reference/phase/name)==prefix(target/phase/name), name
        ready = rows(target / phase / "ready-events")[-1][2]
        old_ready = rows(reference / phase / "ready-events")[-1][2]
        assert ready == old_ready-advances[int(phase[-1])-1]
        line = new[-1][4]
        clocks = old[-1][2]-new[-1][2]
        assert 225<=line<=246 and old[-1][1]==new[-1][1] and new[-1][3]>new[-1][2]
        result.append(dict(previous_VBlank=clocks>BLANK//2, line=line, publish=new[-1][2],
                           ack=new[-1][3], ready=ready,
                           events_sha256=digest(target/phase/"events")))
    return result


def measure(base, reference, series, mesen, output):
    base.mkdir(exist_ok=True, parents=True)
    samples=[]
    def check(advances):
        info=sample(base,reference,series,mesen,advances)
        samples.append(dict(advance=list(advances),phases=info))
        return [r["previous_VBlank"] for r in info]

    low=[0,0]
    high=[65536,65536]
    assert check(low)==[False,False] and check(high)==[True,True]
    # Test the maximum benefit one could gain by removing all of ordinal 14.
    block_max = [38313,38314]
    moved = check(block_max)
    for i in range(2):
        if moved[i]: high[i]=block_max[i]
        else: low[i]=block_max[i]
    # Resolve to two scanlines. Every pass/fail boundary below is measured
    # with the same prior instruction, PPU and DMA history in each phase.
    while max(h-l for h,l in zip(high,low))>2728:
        mid=[(l+h)//2 for l,h in zip(low,high)]
        moved=check(mid)
        for i in range(2):
            if moved[i]:
                high[i]=mid[i]
            else:
                low[i]=mid[i]
    for i in range(2):
        assert all(s["phases"][i]["previous_VBlank"]==(s["advance"][i]>=high[i]) for s in samples)
    report=dict(scope="Only final checked 975 readiness and its tile-ready origin are advanced. Earlier CPU execution, final receiver instructions and DMA are real replay. This is a sensitivity measurement, not a faster ARM.",
                last_failed_advance_master=low,first_passing_advance_master=high,samples=samples)
    output.write_bytes((json.dumps(report,indent=2)+"\n").encode())


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("work","reference","series","mesen","output"):
        parser.add_argument(arg,type=Path)
    a=parser.parse_args()
    measure(a.work.resolve(),a.reference.resolve(),a.series.resolve(),a.mesen.resolve(),a.output.resolve())
