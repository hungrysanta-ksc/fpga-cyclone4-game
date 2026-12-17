# SPDX-License-Identifier: MIT
"""Reconcile each CPU read, queue return and display with fixed shared SPI slots."""
import json
import re
import sys
from pathlib import Path
from report_nes_direct1215 import measure,span,ROOT,P,rows,digest,load,audit
from replay_nes_service1218 import ROOT as W,BASE,times


def column(log,pattern):
    return [tuple(map(int,v)) for v in re.findall(pattern,log)]


def receipts(cpu,log,lead,slots):
    wd=cpu/f"s1-p{lead}-c1"
    origin=rows(wd/"events")[0][2]
    t=times()
    ret=column(log,rf"RETIRE1218 {lead} (\d+) (\d+)")
    assert [g for g,u in ret]==list(range(907,976))
    trace=rows(wd/"queue.log")
    results=[]
    empty=[]
    to_seal=[]
    events={e[0]:e for e in rows(wd/"events")}
    grouped={g:[] for g in range(907,976)}
    for gen,stamp,op,addr,v in trace:
        grouped[gen].append((stamp-origin,op,addr,v))
    for (g,u),line in zip(ret,(W/"output.txt").read_text().splitlines(),strict=True):
        pkt=bytes.fromhex(line)
        got=grouped[g]
        empty.append(sum(addr==0x6000 and v==0 for a,op,addr,v in got))
        to_seal.append(events[g][2]-origin-got[-1][0])
        ready,=[a for a,op,addr,v in got if addr==0x6000 and v==1]
        assert all(v==int(a>=t[g]) for a,op,addr,v in got if addr==0x6000)
        reads=[(addr-0x400000,v) for a,op,addr,v in got if op==1 and addr>=0x400000]
        assert sorted(reads)==sorted(list(enumerate(pkt[1:38]))*2)
        writes=[(addr,v) for a,op,addr,v in got if op==2]
        assert writes==list(enumerate(pkt[47:59]+b"\xa5",0x6010))
        e1,e0=slots[g]
        # Stamps at $601c precede RTL validation. E0 may start only after
        # the head is released, including the independent header reread.
        edge=e1+3082
        pub=got[-1][0]+edge-t[g]
        assert ready>=t[g] and ready+edge-t[g]<pub<u<e0
        results.append([g,ready-t[g],got[-1][0]-ready,u-pub,e0-u])
    assert min(to_seal)>0
    return dict(empty_status_reads=sum(empty),empty_reads_per_frame=span(empty),
                queue_publish_to_seal=span(to_seal),trace_sha256=digest(wd/"queue.log"),bus_accesses=len(trace),
                ready_to_poll=span(r[1] for r in results),poll_to_publish=span(r[2] for r in results),
                publish_to_retire=span(r[3] for r in results),retire_to_E0=span(r[4] for r in results),
                generation_ready_poll_receipt_retire_slack=results)


def report():
    cap=W/"cap01"
    log=(cap/"capture.log").read_text()
    old=(BASE/"cap01/capture.log").read_text()
    primed=(W/"sink01/sink.log").read_text()
    assert "PASS1218 both phases 69 receipts" in primed
    assert "PASS1218 E1 48" in (W/"sink01/crc.log").read_text()
    assert "PASS1217 bad echo 4 missing 1 reseed 2" in (W/"echo03/guards.log").read_text()
    for name in ("cap01/collected.txt","timed01/stream.txt","receiver.txt","direct.hex","output.txt"):
        assert digest(W/name)==digest(BASE/name),name
    for pattern in (r"(?:BEGIN|ARM)1214 [0-9 ]+",r"SERVICE1217 \d+ 40 \d+"):
        assert re.findall(pattern,old)==re.findall(pattern,log)
    pattern=r"SERVICE1217 (\d+) (\d+) (\d+) (\d+)"
    service=column(log,pattern)
    # Replay starts on the recorded whole clock. The sub-clock phase
    # within that tick can change the rounded E0 end by one clock.
    for a,b in zip(service,column(primed,pattern),strict=True):
        assert a[:3]==b[:3] and abs(a[3]-b[3])<=int(a[1]==20)
    slots={g:[s for gen,n,s,end in service if gen==g] for g in range(907,976)}
    assert all(11793<=v-u<=11795 for u,v in slots.values())
    rtl=P/"nes-window1215/rtl01"
    data=measure(W,cap,W/"guard02",W/"cpu04",rtl,paced=True,service=True,shared=True)
    data["scope"]=("1217 linked ARM and fixed input slots. 71 captures. Replay 69 warm Mesen "
        "frames and queue operations on both sinks. Unprimed CPU runs with input pins, "
        "primed receiver reruns on standalone output pins at those same E1/E0 slots. "
        "Compare timing against identical collected data and shared ROM issue traces. "
        "Previous scroll prefix supplied from metadata, checked in WRAM, not applied as HDMA. "
        "Not a fitted board, live planner, physical IRQ timing or measured FPS.")
    data["late_injections"] += [f"common STOP during record lane {i}" for i in range(12)]
    from test_nes_cpu1218 import CASES
    assert json.loads((W/"negative01/results.json").read_text())==list(CASES)
    data["cpu_reject"]=CASES
    data["guards"]+=["4 corrupted echo lanes and one incomplete echo, both banks reseeded",
                     "6 legal lengths 16..256, 42 damaged or truncated or extended E1 packets"]
    prev=json.loads((ROOT/"analysis/nes-window1217.json").read_text())
    first=json.loads((ROOT/"analysis/nes-window1210.json").read_text())
    ref=load(cap/"collected.txt")
    for name in ("nes_sink_spi165.sv","nes_e0_store1194.sv","nes_sink_bus165.sv",
                 "nes_native_queue1191.sv","nes_sram1211.sv"):
        data["sources"][name]=digest(W/"fit01/inputs"/name)
    area=data["area"]
    area["change_vs_1217"]={k:area["board"][k]-prev["area"]["board"][k] for k in area["change_vs_1214"]}
    assert area["change_vs_1217"]["comb"]<0
    arm=data["arm"]
    arm["input_and_output_wire"]=arm["wire_bytes"]+arm["output_wire_bytes"]
    arm["E0_slot"]=3
    arm["output_sha256"]=digest(W/"output.txt")
    for k in ("idle_D0","input_and_output_wire","blocks","receiver_calls","receiver_elf"):
        assert arm[k]==prev["arm"][k]
    for lead,d in data["phases"].items():
        control=audit(W/"cpu03",lead,ref,rtl,first["phases"][str(lead)])
        before=prev["phases"][str(lead)]
        for key in ("map_bus","tile_bus","palette","oam","intervals","frames"):
            assert control[key]==d[key]==before[key]
        d["queue_only"]=receipts(W/"cpu03",log,lead,slots)
        d["queue_only"].update(final_ack=control["final_ack"],latest_line=control["latest_display_line"])
        d["primed"]=receipts(W/"cpu04",primed,lead,slots)
        from replay_nes_service1218 import CPU
        old_events=rows(CPU/f"s1-p{lead}-c1/events")
        events=rows(W/f"cpu04/s1-p{lead}-c1/events")
        assert [a[:3] for a in old_events]==[a[:3] for a in events]
        deltas=[a[7]-b[7] for a,b in zip(events,old_events,strict=True)]
        d["ack_range_vs_1217"]=span(deltas)
        assert max(deltas)<0
        d["ack_delta_1215"]=d.pop("ack_delta_control")
        d["ack_delta_1217"]=d["final_ack"]-before["final_ack"]
        d["ack_delta_unprimed"]=d["final_ack"]-control["final_ack"]
        assert d["ack_delta_1215"]<0 and d["ack_delta_1217"]<0
    return data


if __name__=="__main__":
    data=report()
    Path(sys.argv[1]).write_bytes((json.dumps(data,indent=2)+"\n").encode())
    print(data["area"]["change_vs_1217"])
    for lead,d in data["phases"].items():
        print(lead,d["intervals"],d["latest_display_line"],d["final_ack"],d["ack_delta_1217"],
              d["primed"]["retire_to_E0"])
