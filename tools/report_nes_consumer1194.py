# SPDX-License-Identifier: MIT
"""Compare the same 69 source epochs and the physical DMA/ACK of each screen."""
import argparse
import json
from pathlib import Path

from report_nes_consumer1193 import collect, comparison
from report_nes_lease1185 import BLANK, CLOCK, digest, rows
from replay_nes_overlap1192 import raw


def input_frames(folder, streaming):
    calendar = rows(folder / "input-calendar")
    arms = [json.loads(line) for line in (folder / "arm-timeline.jsonl").read_text().splitlines()]
    result = {}
    for c, arm in zip(calendar, arms):
        gen, _, seal, begin, release = c[:5]
        cmds = arm["wire"]
        reply = arm["reply"]
        d1 = [t for t in cmds if t[0] == "D1"]
        d2 = [t for t in cmds if t[0] == "D2"]
        assert len(d1) == len(d2) and all(a[3] == b[3] == k and a[2] <= b[1] for k, (a, b) in enumerate(zip(d1, d2)))
        assert all(a[2] <= b[1] for a,b in zip(cmds,cmds[1:]))
        assert begin <= reply["first_ready"] <= d1[0][1]
        assert d2[-1][2] == reply["commit_d2"] and c[13] >= release
        if streaming:
            assert reply["capture_streaming"]
        result[gen] = dict(capture_end=seal, physical_source_return=c[4]-seal,
                           previous_bus_start_from_seal=arm["request"]["start"]-seal,
                           previous_EA_from_seal=reply["ea"]-seal,
                           first_ready_from_seal=reply["first_ready"]-seal,
                           first_D1_from_seal=d1[0][1]-seal,
                           data_END_D2_from_seal=d2[-2][2]-seal,COMMIT_D2_from_seal=d2[-1][2]-seal,
                           checked_from_seal=c[14]-seal, D1_B=sum(t[4] for t in d1),
                           first_D1_to_last_D2=d2[-1][2]-d1[0][1],
                           wire_clocks=sum(t[2]-t[1] for t in cmds if t[0] in ("D0","D1","D2","D3")),
                           D1_wire_clocks=sum(t[2]-t[1] for t in d1),
                           D1_to_D2_check_clocks=sum(b[1]-a[2] for a,b in zip(d1,d2)),
                           before_seal_D1=sum(t[2]<=seal for t in d1),before_seal_D2=sum(t[2]<=seal for t in d2))
        if gen==975:
            result[gen]["blocks"]=[dict(index=a[3],wire_bytes=a[4],D1_start=a[1]-seal,
                                        D1_end=a[2]-seal,D2_start=b[1]-seal,D2_end=b[2]-seal)
                                   for a,b in zip(d1,d2)]
    assert list(result)==list(range(907,976))
    return result


def report(baseline, candidate, recovered, board_series):
    result=dict(master_clock=CLOCK, ARM_cycles_per_instruction=3, reentry_floor_master=1080,
                comparison="Same recorded contents, legal capture opportunities and first display origin",
                limits="The linked Cortex-M4 receives hardware D1 payloads over timed SPI replies. The Mesen receiver runs the candidate DMA program. Capture cadence and side-port responses are supplied by the replay; these timings do not measure a live console.")
    for phase in ("phase1","phase2"):
        old=collect(baseline/phase)
        new=collect(candidate/phase)
        recovery=collect(recovered/phase)
        assert recovery["cold_full"]==[916,917],recovery
        assert all(case["public_lines"][1]<=246 for case in (new,recovery))
        delta=comparison(old,new)
        assert delta["identical_source_epochs"]==69
        old_frames=input_frames(baseline/phase,False)
        frames=input_frames(candidate/phase,True)
        assert all((old_frames[g]["capture_end"]-old["first_master"])==(frames[g]["capture_end"]-new["first_master"]) for g in frames)
        # Follow the control's missed VBlank even when the candidate moves to it.
        target_low, target_high=old["g975"]["preceding_246_end_bracket"]
        target_from_seal=[target_low-old_frames[975]["capture_end"], target_high-old_frames[975]["capture_end"]]
        gains=[old_frames[g]["COMMIT_D2_from_seal"]-frames[g]["COMMIT_D2_from_seal"] for g in frames]
        for case in (old,new,recovery):
            for field in ("captures","publications"):
                del case[field]
        result[phase]=dict(control=old,candidate=new,STOP=recovery,change=delta,
                           frames_with_preseal_D1=sum(i["first_D1_from_seal"]<0 for i in frames.values()),
                           min_max_COMMIT_D2_gain=[min(gains),max(gains)],
                           control975=old_frames[975],candidate975=frames[975],
                           target246_from_seal=target_from_seal,
                           candidate_commit_minus_target246_upper=frames[975]["COMMIT_D2_from_seal"]-target_from_seal[1],
                           candidate_validation_minus_target246_upper=frames[975]["checked_from_seal"]-target_from_seal[1],
                           g975_public_VBlank_gain=round(((old["g975"]["publish"]-old["first_master"])-
                                                          (new["g975"]["publish"]-new["first_master"]))/BLANK),
                           earlier_COMMIT_D2_count=sum(x>0 for x in gains),
                           per_generation={g:[old_frames[g]["COMMIT_D2_from_seal"],f["COMMIT_D2_from_seal"]] for g,f in frames.items()})
    physical=rows(board_series/"input-timing")
    assert [r[0] for r in physical]==list(range(905,976))
    raw=[r[-1] for r in physical]
    assert 0<min(raw)<=max(raw)<=35102
    result["raw_return_range"]=min(raw),max(raw)
    result["board_hashes"]={name:digest(board_series/name) for name in
                              ("journal0.txt","journal1.txt","input-timing","durations0","durations1","d1.hex","blocks0.txt")}
    return result


def failed_epoch(partial, reference):
    calendar=rows(partial/"input-calendar")
    baseline=rows(reference/"input-calendar")
    prior=calendar[-1]
    target=baseline[len(calendar)][2] + calendar[0][1]-baseline[0][1]
    start=target-raw(305881)
    after_release=prior[4]+raw(16385)
    old_ea=prior[5]
    assert max(after_release,old_ea)>start
    assert "fixed source opportunity not admissible" in (partial/"error").read_text()
    return dict(gen=prior[0]+1,requested_capture_end=target,requested_capture_start=start,
                original_release_plus_lead_delta=after_release-start,
                previous_target_EA_delta=old_ea-start,raw_error_sha256=digest(partial/"error"))


def supplemental(control, candidate):
    result={}
    for phase in ("phase1","phase2"):
        old=collect(control/phase)
        new=collect(candidate/phase)
        result[phase]=dict(change=comparison(old,new),control_vblanks=old["vblanks"],
                           candidate_vblanks=new["vblanks"],public_lines=new["public_lines"],
                           candidate975=input_frames(candidate/phase,True)[975])
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("baseline","candidate","recovered","series","out"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--fixed-baseline", type=Path,
                        help="Second 1193 calendar with the same physical contents")
    parser.add_argument("--fixed-candidate", type=Path)
    parser.add_argument("--line-lag",type=Path,help="One-scanline lag of early-only offers at identical source epochs")
    parser.add_argument("--lag-control",type=Path,help="Control at all three participants' common epochs")
    parser.add_argument("--lag-nominal",type=Path,help="Nominal candidate at the three-way epochs")
    parser.add_argument("--replayed-series",type=Path,help="Original eager waveform used by the paired replay; compare all timing inputs against selected board")
    parser.add_argument("--backlog",type=Path,help="Selected late-read board service profile folder")
    parser.add_argument("--elfs",type=Path,nargs=4,metavar=("CONTROL","CONTROL_WRAPPER","CANDIDATE","CANDIDATE_WRAPPER"))
    parser.add_argument("--extra-pair",type=Path,nargs=2,
                        help="Independent paired control/candidate schedule")
    parser.add_argument("--historical-pair",type=Path,nargs=2,
                        help="Pair using the older physical captures as lower time limits")
    parser.add_argument("--natural",type=Path,nargs=2,
                        help="Control and candidate each choose the earliest legal capture")
    parser.add_argument("--missed-fixed",type=Path,nargs=2,action="append",default=[],
                        metavar=("PARTIAL_PHASE","REFERENCE_PHASE"))
    args=parser.parse_args()
    if bool(args.fixed_candidate)!=bool(args.fixed_baseline):
        parser.error("The secondary calendar requires both control and candidate runs")
    output=report(args.baseline,args.candidate,args.recovered,args.series)
    if args.fixed_baseline:
        extra=report(args.fixed_baseline,args.fixed_candidate,args.recovered,args.series)
        output["secondary_calendar"]={phase:extra[phase] for phase in ("phase1","phase2")}
    if args.line_lag:
        output["early_offer_lag_raw_clocks"]=1364
        output["one_line_lag"]={}
        for phase in ("phase1","phase2"):
            old=collect((args.lag_control or args.baseline)/phase)
            lag=collect(args.line_lag/phase)
            nominal=collect((args.lag_nominal or args.candidate)/phase)
            diff=comparison(old,lag)
            assert diff["identical_source_epochs"]==69
            sensitivity=comparison(nominal,lag)
            assert sensitivity["identical_source_epochs"]==69
            output["one_line_lag"][phase]=dict(change=diff,nominal_to_delayed=sensitivity,
                                                control_vblanks=old["vblanks"],nominal_vblanks=nominal["vblanks"],
                                                public_lines=lag["public_lines"],
                                                vblanks=lag["vblanks"],
                                                g975=input_frames(args.line_lag/phase,True)[975])
    if args.backlog:
        names=("blocks0.txt","capture-ready0.txt","d1.hex","durations0","durations1",
               "returns0.txt","input-timing","journal0.txt","journal1.txt","seal-times0.txt")
        output["input_bindings"]={
            "eager":{name:digest(args.series/name) for name in names},
            "backlog":{name:digest(args.backlog/name) for name in names}}
        assert output["input_bindings"]["eager"]["d1.hex"]==output["input_bindings"]["backlog"]["d1.hex"]
        if args.replayed_series:
            replay={name:digest(args.replayed_series/name) for name in names}
            assert replay==output["input_bindings"]["eager"]
            output["paired_waveform_matches_selected_board"]=True
        blocks=[r for r in rows(args.series/"capture-ready0.txt") if r[0]==975]
        output["g975_actual_board_offers_from_seal_raw"]=[r[2] for r in blocks]
        output["g975_actual_board_D2_to_offer_backlog_raw"]=[r[5]-r[4] for r in rows(args.backlog/"blocks0.txt") if r[0]==975]
    if args.elfs:
        output["elf_sha256"]=dict(zip(("control","control_fixture","candidate","candidate_fixture"),map(digest,args.elfs)))
    if args.extra_pair:
        output["nominal_pair"]=supplemental(*args.extra_pair)
        assert all(v["change"]["identical_source_epochs"]==69 for v in output["nominal_pair"].values())
    if args.historical_pair:
        historical=supplemental(*args.historical_pair)
        assert all(v["change"]["identical_source_epochs"]==69 for v in historical.values())
        output["historical_minimum_capture_pair"]=historical
    if args.natural:
        output["natural"]=supplemental(*args.natural)
    output["old_capture_start_conflicts"]=[failed_epoch(a,b) for a,b in args.missed_fixed]
    args.out.write_bytes((json.dumps(output,indent=2)+"\n").encode())
