# SPDX-License-Identifier: MIT
"""Couple checked ARM input with the continuous Mesen consumer, retaining the physical capture calendar."""
import argparse
import json
import math
from pathlib import Path
from contextlib import contextmanager
from collections import Counter
from threading import Event, Thread
import traceback

from measure_nes_aperture1164 import ROOT
from replay_nes_lease1185 import run
from report_nes_lease1185 import CLOCK, rows


def wire(n):
    return math.ceil(n*8*CLOCK/2_625_000)

def raw(n):
    return math.ceil(n*46_934*CLOCK/1_000_000_000_000)

def write_schedule(wd, returns, journal, overlap, admission, fixed, pair, capture_profile=None, fixed_floor=False, tile_ready=None):
    totals={r[0]:r[1]+r[-1] for r in rows(returns)}
    physical={r[0]:r[-1] for r in rows(returns.parent/"input-timing")}
    phase=int(journal.stem[-1])
    fixed_times={r[0]:r[2] for r in rows(fixed/f"phase{phase+1}"/"input-calendar")} if fixed else {}
    scan={g:math.ceil(cycles*12*CLOCK/1_000_000_000) for g,cycles,_,_ in rows(returns.parent/f"durations{phase}")}
    side=ROOT.parent/"probes/nes-board1183/tiles02"
    tile={r[0]:r[3] for r in rows(side/f"ready{(6,24)[phase]}.txt")}
    if tile_ready is not None:tile.update(tile_ready)
    partner='nil'
    if pair:
        shared=pair/f"phase{phase+1}"
        shared.mkdir(exist_ok=True,parents=True)
        partner='true'
    result=["return {fixed_floor="+str(fixed_floor).lower()+",overlap="+str(overlap).lower()+",banked="+str(admission=="banked").lower()+",streaming="+str(capture_profile is not None).lower()+f",pair={partner},period={raw(357368)},collection={raw(305881)},lead={raw(16385)},frames={{"]
    for g in range(907,976):
        result.append(f"[{g}]={{raw_release={raw(physical[g])},baseline={raw(totals[g])},old_input={totals[g]},scan={scan[g]},tile={tile[g]},fixed={fixed_times.get(g,0)}}},")
    result.append("}}")
    (wd/"calendar.lua").write_text("\n".join(result))


@contextmanager
def arm_dispatch(wd,dst,args):
    profile = getattr(args, "capture_profile", None)
    blocks = args.ready_profile or args.input_returns.parent / "blocks0.txt"
    production = getattr(args, "production_elf", None)
    if profile is not None:
        from nes_input_oracle1194 import EarlyOracle
        oracle = EarlyOracle(args.arm_input.parent, blocks, build=False,
                             production=production, capture_profile=profile)
    else:
        from nes_input_oracle1192 import Oracle
        oracle = Oracle(args.arm_input.parent, blocks, build=False, production=production)
    if getattr(args, "bridge", None):
        from run_nes_bridge1200 import attach
        attach(oracle,args.planner_reference,args.bridge)
    old_tiles=Counter(row[0]+904 for row in rows(ROOT.parent/"probes/nes-board1183/tiles02/tiles.txt"))
    stop=Event()
    failures=[]
    def read_ready(path):
        while not stop.is_set():
            try:
                return path.read_text()
            except (FileNotFoundError,PermissionError):
                stop.wait(.002)
        return None
    def worker():
        previous_output_end=0
        with (dst/"arm-timeline.jsonl").open("w") as out:
            for g in range(907,977):
                if args.pair_dir and g!=976:
                    candidate=read_ready(wd/f"source-{g}")
                    if candidate is None:return
                    shared=args.pair_dir/dst.name
                    role=getattr(args,'pair_role',int(args.overlap))
                    temp=shared/f"{g}-{role}.tmp";temp.write_text(candidate);temp.rename(shared/f"{g}-{role}")
                    choices = [int(candidate)]
                    for index in range(getattr(args, "pair_count", 2)):
                        if index == role:
                            continue
                        peer = read_ready(shared/f"{g}-{index}")
                        if peer is None:return
                        choices.append(int(peer))
                    temp=wd/f"common-{g}.tmp"
                    temp.write_text(str(max(choices)));temp.rename(wd/f"common-{g}")
                path=wd/f"request-{g}"
                while not path.is_file():
                    if stop.wait(.002):return
                try:
                    values=read_ready(path)
                    if values is None:return
                    values=values.split()
                    gen,start,ack,capture,borrow,first,op3,op7=map(int,values[:8])
                    request=dict(gen=gen,start=start,ack=ack,capture=capture,borrow=bool(borrow),first=bool(first),old_tiles=old_tiles[gen-1])
                    if g==976:request["final_only"]=True
                    if not first:
                        request["reservations"]=[[op3,op3+wire(20)+wire(19)],[op7,op7+wire(20)]]
                    if getattr(args,"bridge",None):
                        if args.mode=="stopside" and len(values)>8:request["previous_cold"]=bool(int(values[8]))
                        request["start"]=max(request["start"],previous_output_end)
                    reply=oracle.request(request)
                    if "first_output" in reply:previous_output_end=reply["exit_clock"]
                    out.write(json.dumps(dict(request=request,reply=reply,wire=oracle.trace))+"\n")
                    out.flush()
                    if g==976:
                        answer=str(reply["e0"])+" "+str(reply["ea"])
                    else:
                        issued_d3=next(start for op,start,*_ in oracle.trace if op=="D3")
                        answer=" ".join(map(str,(reply["first_input"],reply["end_d2"],issued_d3,reply["commit_d2"],
                                                  reply.get("first_output",reply["commit"]),reply["ea"],reply["early_blocks"])))
                except Exception:
                    answer="ERROR "+traceback.format_exc()
                    failures.append(answer)
                temp=wd/f"reply-{g}.tmp"
                temp.write_text(answer);temp.rename(wd/f"reply-{g}")
                if failures:return
    t=Thread(target=worker,daemon=True);t.start()
    try:
        yield
    finally:
        stop.set();t.join()
        if failures:raise RuntimeError(failures[0])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("out","input-returns","arm-input","mesen"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--overlap",action="store_true")
    p.add_argument("--boot-lead-only",action="store_true",help="Set the initial phase on boot, then wait for actual row-check and input completion on successive frames")
    p.add_argument("--admission",choices=("checked","banked"),default="checked")
    p.add_argument("--fixed-captures",type=Path)
    p.add_argument("--pair-dir",type=Path,help="Concurrent on/off consumers rendezvous on the first source opportunity admitted by both")
    p.add_argument("--ready-profile",type=Path,help="Per-D2 collector/packetizer readiness, in RTL raw-clock ticks")
    p.add_argument("--mode",choices=("ok","stopside"),default="ok")
    args=p.parse_args()
    args.scan=args.input_returns.parent
    args.direct=args.scatter=args.row_ticks=args.dma_trace=args.group_blank=args.reuse_channel=True
    args.cart_ticks=1
    args.palette=False
    run(args)
