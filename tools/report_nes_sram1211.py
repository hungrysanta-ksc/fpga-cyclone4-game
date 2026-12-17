# SPDX-License-Identifier: MIT
"""Audit SRAM contention, display leases, actual queue traffic and 65816 bus accesses."""
import argparse
import json
import re
import struct
import tempfile
from pathlib import Path
from build_nes_sram1211 import external
from test_nes_stream1206 import collect
from replay_nes_window1207 import load, BASE, P, BLANK, screen, rows
from report_nes_window1207 import ROOT, digest, placement, block_cost


def prepare(bus,out):
    cap=load(bus/"collected.txt")
    old=load(P/"nes-window1210/bus01/collected.txt")
    ref=load(BASE/"capture03/stream.txt")
    log=(bus/"capture.log").read_text()
    assert "PASS1207 capture" in log and "PASS1209 shared 7888" in log
    assert "PASS1207 guards" in (bus/"guards.log").read_text()
    traffic=list(map(int,re.search(r"PASS1211 SRAM ([\d ]+)",log)[1].split()))
    assert len(traffic)==8 and min(traffic)>0 and max(traffic[-2:])<=7
    events=[list(map(int,x)) for x in re.findall(r"EX1209 (\d+) (\d+) (-?\d+) (\d+) (\d+)",log)]
    sprites=[list(map(int,x)) for x in re.findall(r"OBJ1209 (\d+) (\d+) (-?\d+) (\d+)",log)]
    assert [r[0] for r in events]==[r[0] for r in sprites]==list(range(905,976))
    assert log.count("SIDE1210 ")==71
    out.mkdir()
    timing=[]
    with (out/"stream.txt").open("w") as stream:
        for (g,reads,first,clashes,request),(gg,n,last,release) in zip(events,sprites):
            x=cap[g]
            (raw,seal,free,done,ready),=x["E"]
            assert g==gg and [raw,seal]==old[g]["E"][0][:2]
            assert n==len(x["O"])*8 and free==release==max(request,last+2 if n else seal+1)
            assert raw<=seal<release<=seal+35102
            assert x["M"]==old[g]["M"] and [r[1:] for r in x["O"]]==[r[1:] for r in old[g]["O"]]
            # At most 127 records, so changing the consumer cannot block production.
            assert len(x["W"])<128 and [r[1:] for r in x["W"]]==[r[1:] for r in old[g]["W"]]
            assert all(a==b and v==w and t<ready for t,a,v,b,w in x["W"])
            timing.append([g,first-seal,clashes,request-seal,free-seal,done-seal,ready-seal,
                           ready-old[g]["E"][0][-1]])
            print("B",g,file=stream)
            for op in ("M","O"):
                for event in x[op]:
                    print(op,*event,file=stream)
            print("E",raw,seal,done,ref[g]["E"][0][-1],file=stream)
    collect(out)
    stats=dict(zip(("history_reads","history_writes","queue_bytes_each_way","records","peak_records",
                    "simultaneous_requests","history_max_wait","queue_max_wait"),traffic))
    stats.update(columns=["generation","first_OBJ_query","clashes","END","release","slots","ready","ready_change"],
                 timing=timing,changes=sum(len(x["W"]) for x in cap.values()),
                 peak_changes=max(len(x["W"]) for x in cap.values()),bank_words=71*4096,
                 peak_release=max(r[4] for r in timing),margin=35102-max(r[4] for r in timing),
                 collected_sha256=digest(bus/"collected.txt"),
                 same_issues_as_1206=digest(out/"stream.txt")==digest(BASE/"capture03/stream.txt"))
    print({k:v for k,v in stats.items() if k!="timing"})
    (out/"observed.json").write_bytes((json.dumps(stats,indent=2)+"\n").encode())


def audit(cpu,lead,cap,rtl,baseline):
    directory=cpu/f"s1-p{lead}-c1"
    stats=screen(directory,1,0,True)
    events=rows(directory/"events")
    assert [e[0] for e in events]==list(range(907,976))
    assert all(b[2]-a[2]==BLANK for a,b in zip(events,events[1:]))
    origin=events[0][2]-cap[907]["E"][0][1]
    trace=cpu/f"trace{lead}.txt"
    acks=[]
    previous=906
    previous_clock=-10
    locked=False
    order=(0,1,256,257,512,768,768)
    with trace.open() as fp:
        for count,line in enumerate(fp,1):
            t,op,addr,v,g=map(int,line.split())
            assert t>=previous_clock+2
            previous_clock=t
            at=t-(g-907)*BLANK
            if g!=previous:
                assert g==previous+1 and len(acks)==g-907
                previous=g
                records=cap[g]["W"]
                ready=cap[g]["E"][0][-1]
                head=tail=0
                closed=False
                echo=[]
            if at<0:
                assert op==1 and addr in (0x6060,0x6068,0x6069)
            assert at<BLANK and not (acks and acks[-1][0]==g)
            while tail<len(records) and records[tail][0]<at:
                tail+=1
            if op==1:
                if addr in (0x6060,0x6068):
                    assert v==1
                elif addr==0x6069:
                    assert not locked and not closed
                    assert v==int(tail>head or at>=ready)
                    if v:
                        locked=True
                        length=tail-head
                        final=at>=ready
                        idx=0
                        descriptor=struct.pack("<6H",g-904,g-906,g%2,head,length,int(not final))
                elif 0x410400<=addr<0x41040c:
                    assert locked and descriptor[addr&15]==v
                else:
                    lane=idx%7
                    assert locked and idx<length*7 and addr==0x410000+order[lane]+2*(idx//7)
                    _,a,data,b,expect=records[head+idx//7]
                    assert v==(a&255,a>>8,b&255,b>>8,data,expect,expect)[lane]
                    idx+=1
            elif addr==0x606a:
                assert locked and idx==7*length and v==1
                head+=length
                locked=False
                closed=final
            elif 0x6070<=addr<=0x6073:
                assert closed and addr==0x6070+len(echo)
                echo.append(v)
            else:
                assert op==2 and addr==0x6062 and closed and head==len(records) and v==1
                assert bytes(echo)==struct.pack("<HH",g-904,g&1)
                acks.append((g,t+origin))
    assert acks==[(e[0],e[7]) for e in events]
    ref=rows(P/f"nes-window1209/cpu02/s1-p{lead}-c1/events")
    assert [r[:3] for r in ref]==[r[:3] for r in events]
    for k,label in ((3,"consume"),(6,"show"),(7,"ack")):
        delta=[b[k]-a[k] for a,b in zip(ref,events)]
        stats[label+"_vs_1210"]=dict(min_clocks=min(delta),max_clocks=max(delta),
                                     earlier=sum(d<0 for d in delta),later=sum(d>0 for d in delta))
    stats.update(accesses=count,trace_sha256=digest(trace),tile_sha256=digest(rtl/f"tiles{lead}-1.txt"),
                 ack_delta_1210=stats["final_ack"]-baseline["final_ack"],
                 min_ack_to_capture=min(b[2]-cap[b[0]]["E"][0][1]-a[7] for a,b in zip(events,events[1:])))
    return stats


def report(board,bus,timed,rtl,cpu,guards):
    prior=json.loads((ROOT/"analysis/nes-window1210.json").read_text())
    old=prior["area"]["board"]
    area=placement(board)
    old_blocks=block_cost(P/"nes-window1210/fit01")
    new_blocks=block_cost(board)
    assert sum(new_blocks.values())==area["m9k"]
    assert sum(old_blocks.values())==old["m9k"]
    assert "Found combinational loop" not in (board/"compile.log").read_text(errors="replace")
    with tempfile.TemporaryDirectory() as tmp:
        b=Path(tmp)/"board"
        external(b)
        for item in b.iterdir():
            if item.is_file():
                assert digest(item)==digest(board/"inputs"/item.name),item.name
        temp=Path(tmp)/"timed"
        prepare(bus,temp)
        for f in ("observed.json","stream.txt"):
            assert digest(temp/f)==digest(timed/f)
    guard=(guards/"guards.log").read_text()
    for marker in ("PASS1211 corrupt history","PASS1211 rows","PASS1207 guards"):
        assert marker in guard
    assert "PASS1211 stall 401 records 4812 bytes" in (guards/"stall.log").read_text()
    assert digest(timed/"stream.txt")==digest(BASE/"capture03/stream.txt") or rtl!=BASE/"rtl01"
    if rtl!=BASE/"rtl01":
        for lead in (6,24):
            actual=rows(rtl/f"timing{lead}.txt")
            frames,_=collect(timed)
            assert [(g,j,at) for g,(commands,*_) in frames.items()
                    for j,(at,*_) in enumerate(commands)]==[tuple(r[:3]) for r in actual]
    traffic=json.loads((timed/"observed.json").read_text())
    timing=traffic.pop("timing")
    traffic.pop("columns")
    traffic.update(first_obj_query_range=[min(x[1] for x in timing),max(x[1] for x in timing)],
                   query_conflicts=sum(x[2] for x in timing),
                   release_range=[min(x[4] for x in timing),max(x[4] for x in timing)],
                   worst_release_generations=[x[0] for x in timing if x[4]==traffic["peak_release"]],
                   max_ready_regression=max(x[-1] for x in timing[2:]),
                   min_ready_change=min(x[-1] for x in timing[2:]))
    cap=load(bus/"collected.txt")
    phases={lead:audit(cpu,lead,cap,rtl,prior["phases"][str(lead)]) for lead in (6,24)}
    return dict(scope="905-975 PPU and exporter RTL, four-clock pin transactions with queue CDC after FIFO. "
                      "Always-ready host, prepared ACK fixture, recorded issue times, 65816 replay and trace audit. "
                      "No physical I/O signoff, live firmware or ARM SPI backpressure.",
                pins=dict(history=["7a000","7bfff"],queue=["7c880-7cfff","7d880-7dfff"]),
                traffic=traffic,phases=phases,
                guards=["host stall to full queue, 4812 bytes across wrap","full ring and short read","early ACK and overlap","forward/reverse scratch mismatch",
                        "external history corruption between scans","STOP in write strobe",
                        "partial receipt, STOP and two 4096-byte cold reseeds"],
                area=dict(board=area,removed_m9k=dict(old_blocks-new_blocks),added_m9k=dict(new_blocks-old_blocks),
                          change_vs_1210={k:area[k]-old[k] for k in
                                          ("logic_elements","comb","registers","m9k","memory_bits")}),
                source_sha256={name:digest(board/"inputs"/(name+".sv")) for name in (
                    "nes_sram1211","nes_history1211","nes_window1207","nes_port1207",
                    "nes_native_queue1191","nes_sink_bus165","nes_sink_bridge165","nes_live_joint",
                    "fxpak_nes_screen137_top")})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    prep=sub.add_parser("prepare")
    final=sub.add_parser("report")
    for key in ("bus","timed"):
        prep.add_argument(key,type=Path)
    for key in ("board","bus","timed","rtl","cpu","guards","out"):
        final.add_argument(key,type=Path)
    final.add_argument("--fast-cpu",type=Path)
    args=parser.parse_args()
    if args.action=="prepare":
        prepare(args.bus,args.timed)
    else:
        result=report(args.board,args.bus,args.timed,args.rtl,args.cpu,args.guards)
        if args.fast_cpu:
            # Exhaust all possible line numbers in a field, including interlace.
            for limit in (246,253):
                for y in range(313):
                    assert (225 <= (y&255) < limit)==(225 <= y < limit)
            prior=json.loads((ROOT/"analysis/nes-window1210.json").read_text())
            cap=load(args.bus/"collected.txt")
            result["fast_phases"]={}
            for lead in (6,24):
                folder=f"s1-p{lead}-c1"
                for name in ("inputs.json","sides.txt"):
                    assert digest(args.cpu/folder/name)==digest(args.fast_cpu/folder/name)
                v=audit(args.fast_cpu,lead,cap,args.rtl,prior["phases"][str(lead)])
                assert v["min_ack_to_capture"]>0 and v["intervals"]==68 and v["latest_display_line"]<=246
                result["fast_phases"][lead]=v
                print("fast",lead,v["intervals"],v["latest_display_line"],v["final_ack"],v["ack_delta_1210"])
        args.out.write_bytes((json.dumps(result,indent=2)+"\n").encode())
        print(result["area"]["change_vs_1210"])
        for lead,v in result["phases"].items():
            print(lead,v["intervals"],v["latest_display_line"],v["final_ack"],v["ack_delta_1210"])
