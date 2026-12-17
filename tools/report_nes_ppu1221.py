# SPDX-License-Identifier: MIT
"""Link the actual PPU/ROM trace, independent slot oracle and 65816 bus log."""
from collections import defaultdict
import json
from pathlib import Path
import re
import sys
import tempfile

import report_nes_local1220 as prior
from report_nes_local1220 import P, OLD, RTL, audit, bursts, result, digest, rows
from report_nes_sram1211 import placement, block_cost
from build_nes_ppu1221 import stage

W=P/"nes-window1221"


def area(work=None,generate=stage,baseline=1220):
    work=work or W/"fit02"
    inputs=work/"inputs"
    with tempfile.TemporaryDirectory() as tmp:
        b=Path(tmp)/"board"
        generate(b)
        changed={}
        for path in b.rglob("*"):
            if not path.is_file():
                continue
            name=path.relative_to(b)
            sha=digest(path)
            assert digest(inputs/name)==sha,name
            old=(prior.W/"fit04/inputs" if baseline==1220 else W/"fit02/inputs")/name
            if not old.exists() or digest(old)!=sha:
                changed[str(name)]=sha
    # Loader chip/lane selection, physical read order, boot reply conversion.
    for pos in range(0x60000):
        native=pos if pos<0x40000 else 0x200000+(pos&0x1ffff)
        pin=native if pos<0x40000 else (native&~15)|((native&7)<<1)|((native&8)>>3)
        chip,lane=((pos>>1)&1,pos&1) if pos<0x40000 else (pos&1,(pos>>3)&1)
        assert pin&3==chip*2+lane
        raw=pin if pos<0x40000 else (pin&~15)|((pin&1)<<3)|((pin>>1)&7)
        assert raw==native and (raw&0x3ffff)|((raw>>21)<<18)==pos
    cost=placement(work)
    assert cost["m9k"]==sum(block_cost(work).values())<=56
    logs=(work/"compile.log").read_text(errors="replace")
    assert cost["fit"] and cost["sta_report"] and "Full Compilation was successful" in logs
    assert not any(x in logs for x in ["Read_sdc failed","Found combinational loop","Critical Warning"])
    slacks=defaultdict(list)
    for test,val in re.findall(r"Worst-case (.*?) slack is ([-.0-9]+)",logs):
        slacks[test].append(float(val))
    assert len(slacks)==5 and all(len(a)==3 and min(a)>=0 for a in slacks.values())
    fit=(work/"output_files/board.fit.rpt").read_text(errors="replace")
    labs=int(re.search(r"Total LABs:\s+partially or completely used\s*;\s*(\d+) / 963",fit)[1])
    sta=(work/"output_files/board.sta.rpt").read_text(errors="replace")
    io={k:[int(a),int(b)] for k,a,b in re.findall(
        r"Unconstrained (Clocks|Input Ports|Output Ports)\s*;\s*(\d+)\s*;\s*(\d+)",sta)}
    assert io["Clocks"]==[0,0] and len(io)==3
    return dict(board=cost,labs=labs,comb_free=15408-cost["comb"],
                comb_delta=cost["comb"]-result(baseline)["area"]["board"]["comb"],
                worst_ns={k:min(x) for k,x in slacks.items()},
                unconstrained_setup_hold=io,changed_inputs=changed)


def replay(folder,stem,first_slot=prior.FIRST):
    log=(folder/(stem+".log")).read_text()
    assert "PASS1221 board=" in log and "** Fatal:" not in log and "Errors: 0," in log
    tr=[list(map(int,r.split())) for r in re.findall(r"TRACE1221 +([0-9 ]+)",log)]
    ends=defaultdict(dict)
    for g,i,n,t in re.findall(r"DONE1220 (\d+) (\d+) (\d+) (\d+)",log):
        g=int(g)
        if g==975 and int(i)==1 and ends[g]:
            break
        assert int(i)==len(ends[g])+1
        ends[g][int(n)]=int(t)
    src=rows(folder/(stem+".txt"))
    for line,info in zip(tr,src,strict=True):
        g,k,size,first,last,ready,paid,_=info
        assert line[0]==g and line[-1]==paid and len(line)==8
        assert k==len(ends[g]) and ends[g][size]==last and last<ready
        if paid:
            assert first_slot<=first<prior.FIRST+18*341*4
        else:
            assert first==-1
    return src,ends,tr


def check(lead,cap):
    key=str(lead)
    name=f"s1-p{lead}-c1"
    cpu=W/"cpu02"
    meta=audit(cpu,lead,cap,RTL,result(1210)["phases"][key])
    risk={x[0] for x in result(1220)["phases"]["window"]["6"]["focus"]}
    assert len(risk)==13 and meta["intervals"]==68
    assert meta["latest_display_line"]<=246 and meta["min_ack_to_capture"]>0
    stem=f"source1-{lead}"
    src,ends,full=replay(W/"rom02",stem)
    assert [x[0] for x in src]==list(range(905,976))
    assert [x[1:4] for x in full]==list(json.loads((W/"rom02/counts.json").read_text()).values())
    assert sum(x[-1] for x in full)==0
    now=bursts(cpu/name)
    before=bursts(OLD/name)
    for f in ("dma-events","events","access","oam-port"):
        assert digest(cpu/name/f)==digest(OLD/name/f),f
    def warnings(directory):
        return re.findall(rb"Uninitialized memory read: \$([0-9a-fA-F]+)",(directory/name/"mesen.log").read_bytes())
    assert warnings(cpu)==warnings(OLD)
    prev=prior.W/"cpu02"/name
    last=rows(prev/"events")
    focus=[]
    deadlines=[]
    margins=[]
    ranges=[]
    sides=rows(cpu/name/"polls.txt")
    for row,old,side,info in zip(rows(cpu/name/"events"),last,sides,src[2:],strict=True):
        g,k,size,first,end,ready,paid,traffic=info
        assert row[:3]==old[:3] and row[0]==g and row[6]<row[7]
        _,seal,free,done,complete=cap[g]["E"][0]
        ready=max(ready,done)
        assert side[:3]==[g,ready-seal,size] and side[5]<ready-seal<=side[6]
        offset=seal-row[2]
        deadline=before[g][0][0]+offset
        assert now[g][0][0]+offset>=ready
        deadlines.append(deadline-ready)
        count=0
        for a,n in before[g]:
            count+=n
            ranges.append(a+offset-ends[g][count])
        assert count==size
        if g in risk:
            margins.append(deadline-ready)
            focus.append([g,deadline,ready,deadline-ready,old[8],row[8],row[7]-old[7]])
    assert len(focus)==13 and min(deadlines)>=0 and min(ranges)>=0
    meta.update(focus=focus,min_original_first_margin=min(deadlines),min_focus_margin=min(margins),
                original_first_misses=0,tile_bursts=len(ranges),min_burst_margin=min(ranges),
                focus_bursts=sum(len(now[g]) for g in risk),unchanged_mesen_warnings=len(warnings(cpu)),
                ack_delta_1220_window=meta["final_ack"]-last[-1][7],
                ack_delta_1219=meta["final_ack"]-result(1219)["phases"][key]["final_ack"],
                ack_delta_1217=meta["final_ack"]-result(1217)["phases"][key]["final_ack"],
                bytes_71=sum(r[2] for r in src),trace_totals=[sum(c) for c in list(zip(*full))[1:]],
                supply_sha256=digest(W/"rom02"/(stem+".txt")))
    # Separately charge the shortened VMADD/OAMADD setup. Keep the control
    # above so changed polling alignment cannot hide a missed 1219 deadline.
    opt=W/"zero02"
    candidate=audit(opt,lead,cap,RTL,result(1210)["phases"][key])
    assert candidate["intervals"]==68 and candidate["latest_display_line"]<=246
    assert candidate["min_ack_to_capture"]>0 and warnings(opt)==warnings(OLD)
    changed=bursts(opt/name)
    times=rows(opt/name/"events")
    polls=rows(opt/name/"polls.txt")
    slack=[]
    delta=[]
    for row,old,poll,info in zip(times,last,polls,src[2:],strict=True):
        g=row[0]
        assert row[:3]==old[:3] and row[6]<row[7] and g==poll[0]==info[0]
        _,seal,_,done,_=cap[g]["E"][0]
        ready=max(info[5],done)
        assert poll[1]==ready-seal and poll[5]<poll[1]<=poll[6]
        assert [n for _,n in changed[g]]==[n for _,n in now[g]]
        slack.append(changed[g][0][0]+seal-row[2]-ready)
        if g in risk:
            delta.append([g,row[8],row[7]-old[7],changed[g][0][0]-before[g][0][0]])
    assert min(slack)>=0 and candidate["final_ack"]<=last[-1][7]
    candidate.update(min_actual_margin=min(slack),ack_delta_1220_window=candidate["final_ack"]-last[-1][7],
                     ack_delta_1217=candidate["final_ack"]-result(1217)["phases"][key]["final_ack"],
                     focus_columns=["g","line","ack_delta_1220_window","first_dma_delta_1219"],focus=delta)
    meta["zero_address"]=candidate
    return meta


def tail(lead):
    stem=f"source1-{lead}"
    folder=W/"tail01"
    assert "PASS1221 alias row generation collision full STOP=6 cold=6" in (folder/"guards.log").read_text()
    first,_,main=replay(W/"rom02",stem)
    extra,_,tr=replay(folder,stem)
    assert [x[1:4] for x in tr]==list(json.loads((folder/"counts.json").read_text()).values())
    assert all(a[:7]==b[:7] for a,b in zip(first,extra,strict=True))
    assert all(a[-2:]==b[-2:] for a,b in zip(main,tr,strict=True))
    miss,_,short=replay(folder,f"miss-{lead}")
    assert [x[0] for x in miss]==[970,975] and miss[0][6]==1
    assert short[0][1:4]==tr[65][1:4] and short[0][-2]+1==tr[65][-2]
    return dict(totals=[sum(c) for c in list(zip(*tr))[1:]],
                missing_g970=dict(first=miss[0][3],ready=miss[0][5],normal_ready=first[65][5],
                                  paid=miss[0][6],dmc=short[0][3]))


def report():
    cap,info=prior.capture()
    return dict(scope="Dedicated direct CHR ROM image. Timed port replay of PPU pairs and Mesen PRG/DMC traffic. Separate 65816 replay, no physical FPS.",
                area=area(),collector_1220=info,
                bus_sha256=digest(W/"bus03/bus.tsv"),
                trace_columns=["ppu_pairs","prg_reads_including_dmc","dmc","physical_prg",
                               "safe_slots","cached_pairs","additional_chr_reads"],
                focus_columns=["g","original_first_dma","ready","margin","line_1220_window",
                               "line_1221","ack_delta_1220_window"],
                phases={lead:check(lead,cap) for lead in (6,24)},
                tail_232_260={lead:tail(lead) for lead in (6,24)})


if __name__=="__main__":
    data=report()
    for lead,meta in data["phases"].items():
        print(lead,*(meta[x] for x in ("intervals","latest_display_line","final_ack",
              "min_original_first_margin","min_focus_margin","min_burst_margin","ack_delta_1220_window")))
    Path(sys.argv[1]).write_bytes((json.dumps(data,indent=2)+"\n").encode())
