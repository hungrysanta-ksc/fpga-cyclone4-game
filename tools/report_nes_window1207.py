# SPDX-License-Identifier: MIT
"""Require a byte-for-byte CPU bus replay before crediting any display savings."""
from collections import Counter
from pathlib import Path
import argparse
import json
import re
from replay_nes_window1207 import BASE, P, BLANK, load, screen, rows
from report_nes_lease1185 import CLOCK, digest
from build_nes_window1207 import ROOT, MODULES


def placement(folder):
    reports=folder/"output_files"
    summary=(reports/"board.fit.summary").read_text(errors="replace")
    rpt=(reports/"board.fit.rpt").read_text(errors="replace")
    def total(name):
        return int(re.search(name+r"\s*;?\s*:?\s*([\d,]+) /",summary+"\n"+rpt)[1].replace(",",""))
    hierarchy={}
    mapped=(reports/"board.map.rpt").read_text(errors="replace")
    for line in mapped.splitlines():
        row=[x.strip() for x in line.split(";")]
        if len(row)>10 and row[1] in ("|nes_port1207:cart|","|nes_stream1206:slots|",
                "|nes_window1207:journal|","|nes_sink_bridge165:sink|","|nes_native_spi165:native_spi|",
                "|nes_native_export203:native_export|","|nes_native_queue1191:native_records|") and "(" in row[2]:
            hierarchy[row[1].strip("|")]=dict(comb=int(row[2].split()[0]),ff=int(row[3].split()[0]))
    memories={}
    for line in rpt.splitlines():
        cols=line.split(";")
        if len(cols)>19 and ":cart|" in cols[1] and "altsyncram:" in cols[1] and cols[19].strip().isdigit():
            name=cols[1].split("altsyncram:")[1].split("|")[0]
            memories[name]=dict(type=cols[2].strip(),blocks=int(cols[19]))
    return dict(inclusive_entities=hierarchy,cart_memories=memories,
                logic_elements=total("Total logic elements"),comb=total("Total combinational functions"),
                registers=total("Dedicated logic registers"),memory_bits=total("Total memory bits"),
                m9k=total("M9Ks"),fit=summary.startswith("Fitter Status : Successful"),
                sta_report=(reports/"board.sta.rpt").exists())


def block_cost(folder):
    # Count leaf RAM cells once, including RAM outside the new cartridge port.
    cost=Counter()
    for line in (folder/"output_files/board.fit.rpt").read_text(errors="replace").splitlines():
        cols=line.split(";")
        if len(cols)>19 and "altsyncram:" in cols[1] and cols[19].strip().isdigit():
            owner,name=cols[1].strip("| ").split("altsyncram:",1)
            cost[owner.split("|")[0]+"/"+name.split("|")[0]]+=int(cols[19])
    return cost


def report(source,cpu,bus,board):
    compact=(board/"inputs/nes_rows1208.sv").exists()
    modules=MODULES+(["nes_rows1208","nes_queue_ram1208"] if compact else [])
    shared=(board/"inputs/nes_obj1209.sv").exists()
    if shared:
        modules.append("nes_obj1209")
    for m in modules:
        expected=(ROOT/"src/nes/rtl"/(m+".sv")).read_text()
        if compact and m=="nes_port1207":
            expected=expected.replace("nes_window1207 journal","nes_window1207 #(.ROW_BUFFER(1)) journal")
        assert expected==(board/"inputs"/(m+".sv")).read_text(),m
    assert "PASS1207 guards" in (bus/"guards.log").read_text()
    trace=(bus/"capture.log").read_text()
    assert "PASS1207 bus" in trace and "PASS1207 capture" in trace
    collected=load(bus/"collected.txt")
    if compact:
        assert "PASS1208 masks 2105344" in (bus/"mask1208_tb.log").read_text()
        assert "PASS1206 stop" in (bus/"stream1206_guard_tb.log").read_text()
        assert "PASS1208 queue and row guards" in (bus/"guards.log").read_text()
        peak=int(re.search(r"PASS1208 banks peak_rows=(\d+)",trace)[1])
        assert 1<=peak<=8
        reference=load(source/"collected.txt")
        assert sorted(collected)==sorted(reference)==list(range(905,976))
        for g,x in collected.items():
            # Only the cold drain time changes: full transfers now start
            # during capture. All warm writes and issue times stay pinned.
            assert x["M"]==reference[g]["M"] and x["O"]==reference[g]["O"]
            assert x["W"]==reference[g]["W"]
            end=4 if g<=906 else 5
            actual=x["E"][0]
            baseline=reference[g]["E"][0]
            if shared:
                # The prior owner returned the source on the first possible
                # edge. The shared reader holds it through its final response.
                assert actual[:2]+actual[3:]==baseline[:2]+baseline[3:]
            else:
                assert actual[:end]==baseline[:end]
    else:
        assert digest(bus/"collected.txt")==digest(source/"collected.txt")
    originals=load(BASE/"capture03/stream.txt")
    for g,x in collected.items():
        (raw,seal,free,done,ready),=x["E"]
        assert x["M"]==originals[g]["M"] and x["O"]==originals[g]["O"]
        assert [raw,seal,done]==originals[g]["E"][0][:3]
        assert len(x["M"])==957 and raw<=seal<free<=seal+35102
        if g>906:
            assert done<=ready and len(x["W"])<=128
            assert all(a==b and v==w and t<ready for t,a,v,b,w in x["W"])
    marks=[x["E"][0] for g,x in collected.items() if g>906]
    result=dict(scope="PPU replay, two bus transcripts, continuous warm map, side DMA staging from 1206",
                generation=[905,975],warm=[907,975],cold_pages=2,
                page_writes=sum(len(x["M"]) for x in collected.values()),
                checked_changes=sum(len(x["W"]) for x in collected.values()),
                max_changes=max(len(x["W"]) for x in collected.values()),
                collected_sha256=digest(bus/"collected.txt"),
                max_source_release=max(x["E"][0][2]-x["E"][0][1] for x in collected.values()),
                min_last_tap_lead=min(s-r for r,s,*_ in marks),
                max_ready_after_seal=max(x[4]-x[1] for x in marks),
                max_slots_after_seal=max(x[3]-x[1] for x in marks),
                guards=["held full ring","short consume","overlap","early ACK",
                        "page corruption","STOP after 17 writes","two 4096-byte reseeds"],
                phases={})
    for lead in (6,24):
        name=f"s1-p{lead}-c1"
        current=screen(cpu/name,1,0,True)
        assert current["frames"]==69 and current["gap_histogram"]=={1:68}
        events=rows(cpu/name/"events")
        origin=events[0][2]-marks[0][1]
        addr=Counter()
        acks=[]
        count=0
        prev=-10
        with (cpu/f"trace{lead}.txt").open() as fp:
            for line in fp:
                at,op,a,v,g=map(int,line.split())
                assert at>=prev+2 and 907<=g<=975
                if a==0x6062:
                    assert op==2 and v==1
                    acks.append((g,at+origin))
                addr[a]+=1
                count+=1
                prev=at
        assert f"BUS1207 {lead} {count}\n" in trace
        assert acks==[(e[0],e[7]) for e in events]
        assert addr[0x606a]==sum(e[9] for e in events)
        margin=min(b[2]-collected[b[0]]["E"][0][1]-a[7] for a,b in zip(events,events[1:]))
        assert margin>0 and all(b[2]-a[2]==BLANK for a,b in zip(events,events[1:]))
        current.update(checked_accesses=count,trace_sha256=digest(cpu/f"trace{lead}.txt"),
                       locked_prefixes=addr[0x606a],status_reads=addr[0x6069],
                       min_ack_to_next_capture=margin,
                       max_seal_to_last_consume_excluding_first=max(e[3]-e[2] for e in events[1:]))
        for mode in ("early02","prefix02"):
            ref=screen(BASE/mode/name,1,0,mode=="prefix02")
            gain=ref["final_ack"]-current["final_ack"]
            current[mode]=dict(reference_intervals=ref["intervals"],ack_saved_clocks=gain,
                               ack_saved_ms=round(gain*1000/CLOCK,6))
        result["phases"][lead]=current
    result["area"]={"1194":placement(P/"nes-board1194/fit08"),
                    "shared_lookup":placement(board)}
    if compact:
        result["area"]["1207"]=placement(P/"nes-window1207/fit03")
        result["area"]["row_buffer"]=result["area"].pop("shared_lookup")
        old=block_cost(P/"nes-window1207/fit03")
        new=block_cost(board)
        area=result["area"]
        assert sum(old.values())==area["1207"]["m9k"] and sum(new.values())==area["row_buffer"]["m9k"]
        area["removed_m9k"]=dict(old-new)
        area["added_m9k"]=dict(new-old)
        area["change_vs_1207"]={k:area["row_buffer"][k]-area["1207"][k]
                                for k in ("m9k","logic_elements","comb","registers","memory_bits")}
        result.update(peak_rows=peak,physical_bank_word_checks=71*2048*2*2,
                      mask_cases=2105344,initial_drain_after_seal=[
                          x["E"][0][4]-x["E"][0][1] for g,x in collected.items() if g<=906])
        result["scope"]+="; testbench cold drain and source return, no board-level automatic fallback"
        result["guards"]+=["9th row refused","noncanonical map","zero slot","column sequence",
                           "external SRAM strobes and stop","BG and OBJ restart"]
        assert all(r["trace_sha256"]==digest(P/f"nes-window1207/cpu01/trace{k}.txt")
                   for k,r in result["phases"].items())
    elif (board.parent/"fit02").exists():
        result["area"]["register_lookup"]=placement(board.parent/"fit02")
    result["area"]["limit"]=dict(m9k=56,logic_elements=15408)
    if shared:
        from report_nes_obj1209 import check_shared
        check_shared(result,source,board,bus,collected,trace)
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for k in ("source","cpu","bus","board","out"):
        parser.add_argument(k,type=Path)
    a=parser.parse_args()
    a.out.write_bytes((json.dumps(report(a.source,a.cpu,a.bus,a.board),indent=2)+"\n").encode())
