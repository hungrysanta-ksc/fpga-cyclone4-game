# SPDX-License-Identifier: MIT
"""Check the coupled 1214 capture, pin traffic, independent map and display replay."""
import json
import re
import sys
import tempfile
from pathlib import Path
from build_nes_unified1214 import unified
from test_nes_unified1214 import schedule,CANDIDATE,WIRE,read_blocks
from verify_nes_wait1214 import validate
from report_nes_sram1211 import (audit,block_cost,collect,digest,load,placement,prepare,
                                 rows,BLANK,P,ROOT)


def span(values):
    xs=list(values)
    return [min(xs),max(xs)]


def measure(root,bus,wire,cpu,rtl):
    fit=root/"fit01"
    inputs=fit/"inputs"
    prev=json.loads((ROOT/"analysis/nes-window1213.json").read_text())
    first=json.loads((ROOT/"analysis/nes-window1210.json").read_text())
    board=placement(fit)
    prior=prev["area"]["board"]
    area=dict(board=board,change_vs_1213={k:board[k]-prior[k] for k in
              ("logic_elements","comb","registers","m9k","memory_bits")})
    assert board["m9k"]==sum(block_cost(fit).values())==56
    log=(fit/"compile.log").read_text(errors="replace")
    assert "Reading SDC File" in log and "Read_sdc failed" not in log and "Found combinational loop" not in log
    if not board["fit"]:
        assert "Error (170011)" in log
        area["over_comb"]=board["comb"]-15408
    guards=(bus/"guards.log").read_text()
    for marker in ("PASS1211 rows","PASS1211 corrupt history","PASS1207 guards"):
        assert marker in guards
    assert "PASS1211 stall 401 records 4812 bytes" in (wire/"stall.log").read_text()
    diff=(wire/"wire.log").read_text()
    assert "PASS1213 SPI" in diff and "** Fatal:" not in diff
    samples=[tuple(map(int,r)) for r in re.findall(r"CELL1213\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(-?\d+)",diff)]
    assert len(samples)==43 and all(mode and delta==-2*n for _,_,mode,n,delta in samples)
    assert "PASS1213 SPI blocks=47" in diff
    timing=root/"timed01"
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        unified(tmp/"stage")
        for src in (tmp/"stage").iterdir():
            if src.is_file():
                assert digest(src)==digest(inputs/src.name),src.name
        schedule(tmp/"receiver.txt")
        assert digest(tmp/"receiver.txt")==digest(root/"receiver.txt")
        prepare(bus,tmp/"timing")
        for name in ("stream.txt","observed.json"):
            assert digest(tmp/"timing"/name)==digest(timing/name)
    log=(bus/"capture.log").read_text()
    assert "PASS1207 capture" in log and "** Fatal:" not in log
    counts=list(map(int,re.search(r"PASS1214 ARM (\d+) (\d+) (\d+)",log).groups()))
    assert counts[0]==1216 and counts[1]>8*counts[2]
    arm=validate(root,log)
    assert "PASS1213 exporter 67947 map 4138 other" in log
    start={int(g):int(at) for g,at in re.findall(r"BEGIN1214 (\d+) (\d+)",log)}
    assert len(start)==71 and all(start[g+1]-start[g]==BLANK for g in range(907,975))
    transfers=[tuple(map(int,r)) for r in re.findall(r"ARM1214 (\d+) (\d+) (\d+) (\d+) (\d+)",log)]
    packets=read_blocks(WIRE)
    d3={g:t for g,j,op,t,end in transfers if op==211}
    commit={g:end for g,j,op,t,end in transfers if op==210 and j==len(packets[g])-1}
    assert len(commit)==len(d3)==71
    cap=load(bus/"collected.txt")
    armed={g:start[g]+cap[g]["E"][0][1] for g in start}
    for g in start:
        assert start[g]+cap[g]["E"][0][2] < d3[g] < commit[g]
    arm.update(blocks=counts[0],wire_bytes=counts[1],idle_D0=counts[2],
               receiver_elf=digest(CANDIDATE),payload_sha256=digest(WIRE),
               schedule_sha256=digest(root/"receiver.txt"),clock_MHz=84,cycles_per_instruction=3,
               spi_half_period_ns=192,setup_hold_gap_ns=[200,200,2000],
               commit_D2_after_seal=span(commit[g]-armed[g] for g in start if g>=907))
    traffic=json.loads((timing/"observed.json").read_text())
    timeline=traffic.pop("timing")
    traffic.pop("columns")
    old=json.loads((P/"nes-window1213/timed01/observed.json").read_text())["timing"]
    for k in ("records","history_reads","history_writes","changes","queue_bytes_each_way"):
        assert traffic[k]==prev["traffic"][k]
    traffic["peak_queue_1213_immediate_host"]=prev["traffic"]["peak_records"]
    traffic["peak_release_1213_immediate_host"]=prev["traffic"]["peak_release"]
    traffic["worst_generations"]=[r[0] for r in timeline if r[4]==traffic["peak_release"]]
    traffic["export_conflicts"]=sum(r[2] for r in timeline)
    traffic["release_range"]=span(r[4] for r in timeline)
    traffic["ready_delta_1213"]=span(r[6]-u[6] for r,u in zip(timeline,old) if r[0]>=907)
    assert traffic["peak_release"]<=35102 and traffic["peak_records"]<401
    frames,_=collect(timing)
    issues=[(g,j,at) for g,(commands,*_) in frames.items() for j,(at,*_) in enumerate(commands)]
    phases={}
    for lead in (6,24):
        assert issues==[tuple(r[:3]) for r in rows(rtl/f"timing{lead}.txt")]
        control=root/"cpu01"
        path=f"s1-p{lead}-c1"
        assert cpu!=control and digest(control/path/"inputs.json")==digest(cpu/path/"inputs.json")
        original=audit(control,lead,cap,rtl,first["phases"][str(lead)])
        stats=audit(cpu,lead,cap,rtl,first["phases"][str(lead)])
        for k in ("map_bus","tile_bus","palette","oam"):
            assert stats[k]==original[k]
        stats["control_1213_receiver"]={k:original[k] for k in
            ("intervals","latest_display_line","final_ack","trace_sha256","events_sha256")}
        stats["control_1213_receiver"]["ack_delta_1213"]=original["final_ack"]-prev["phases"][str(lead)]["final_ack"]
        events=rows(cpu/f"s1-p{lead}-c1/events")
        stats["display_to_ack_clocks"]=span(e[7]-e[6] for e in events)
        assert all(e[6]<e[7] and 225<=e[8]<=246 for e in events)
        assert stats["display_to_ack_clocks"][1]<236
        stats["control_1213_receiver"]["display_to_ack_clocks"]=span(
            e[7]-e[6] for e in rows(control/path/"events"))
        ack={e[0]:e[7]-e[2]+armed[e[0]] for e in events}
        assert stats["frames"]==69 and stats["min_ack_to_capture"]>0
        delta=stats["final_ack"]-prev["phases"][str(lead)]["final_ack"]
        stats.update(ack_delta_1213=delta,
                     min_prior_display_ack_to_D3=min(d3[g]-ack[g-1] for g in range(908,976)),
                     commit_D2_after_display_ack=span(commit[g]-ack[g] for g in ack),
                     commit_later_than_ack=sum(commit[g]>ack[g] for g in ack))
        stats["min_display_ack_to_next_seal"]=min(armed[g+1]-ack[g] for g in range(907,975))
        assert stats["min_prior_display_ack_to_D3"]>0 and stats["min_display_ack_to_next_seal"]>0
        stats["meets_target"]=stats["intervals"]==68 and stats["latest_display_line"]<=246 and delta<=0
        phases[lead]=stats
    return dict(scope="Collected 71 PPU stimuli with queue, SRAM, live SPI pins and D3 mailbox. "
                "Linked 1195 receiver gaps plus idle polls, checked again with busy replies. "
                "Direct 65816 display replay uses separate FPGA history checks and does not await ARM COMMIT. "
                "Echo generation and bank from X/Y after the final live check. "
                "Not a full live firmware, output SPI/IRQ, physical timing or FPS test.",
                traffic=traffic,arm=arm,phases=phases,area=area,
                differential=dict(map_blocks=len(samples),ready_clocks_saved=span(-r[4] for r in samples)),
                guards=["raw checksum and public checksum, independent 1213 SPI bytes",
                        "401 records full and wrap, damaged SRAM", "STOP in header and between two cell writes",
                        "short D1, wrong D3, partial map abort", "injected history fault, STOP and two cold reseeds"],
                sources={name:digest(inputs/name) for name in prev["sources"]})


if __name__=="__main__":
    root,cap,wire,cpu,rtl,output=map(Path,sys.argv[1:])
    result=measure(root,root/cap,root/wire,root/cpu,rtl)
    output.write_bytes((json.dumps(result,indent=2)+"\n").encode())
    print(result["area"]["change_vs_1213"],result["arm"])
    for lead,s in result["phases"].items():
        print(lead,s["intervals"],s["latest_display_line"],s["final_ack"],s["ack_delta_1213"])
