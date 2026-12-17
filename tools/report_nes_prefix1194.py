# SPDX-License-Identifier: MIT
"""Bind early and backlogged D1 blocks to source leases, checked map reads and STOP."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

from report_nes_guards1192 import file_hash, payloads
from report_nes_shared1191 import checked_records, verified_log, rows


def frames(path):
    out=defaultdict(list)
    for row in rows(path):
        gen,i,_,length,last,ready,status,read,pop,_=row
        assert i==len(out[gen]) and length>0 and last<=ready<status<read<pop
        out[gen].append(row)
    return out


def report(reference, early, late, held, port, fit, guards, discard, timing_report):
    wire=payloads(early/"d1.hex")
    assert wire==payloads(late/"d1.hex")
    samples=frames(early/"blocks0.txt")
    backlog=frames(late/"blocks0.txt")
    assert sorted(samples)==list(range(905,976)) and samples.keys()==backlog.keys()
    assert all(len(wire[g,r[1]])==r[3] for g,rr in samples.items() for r in rr)
    assert all(wire[g,0][:2]==bytes.fromhex("e000") and wire[g,0][4:12]==bytes.fromhex("2237000000000000") for g in samples)
    early_counts=[sum(r[8]<0 for r in rr) for rr in samples.values()]
    assert min(early_counts)>0
    result={"stage":"1194","selected_board":fit.name,"source_groups":len(samples),
            "blocks":len(wire),"eager_and_late_wire_sha256":file_hash(early/"d1.hex"),
            "eager_D2s_before_seal_range":[min(early_counts),max(early_counts)]}
    result["source_returns"]={}
    for folder,key in [(early,"eager"),(late,"late")]:
        series=rows(folder/"returns0.txt")
        assert [r[0] for r in series]==list(samples)
        assert all(0<r[1]<=35102 for r in series)
        for phase in (0,1):
            p=f"journal{phase}.txt"
            assert checked_records(folder/p)==checked_records(reference/p)
        vals=[r[1] for r in series[2:]]
        result["source_returns"][key]={"warm_69_range_raw_clocks":[min(vals),max(vals)],
                                      "journal_sha256":file_hash(folder/"journal0.txt")}
    high=rows(held/"returns")
    assert [r[0] for r in high]==list(range(950,964))
    assert all(0<r[1]<=35102 for r in high)
    assert payloads(held/"d1.hex")=={k:v for k,v in wire.items() if 950<=k[0]<=963}
    result["source_returns"]["concurrent_128_old_bindings"]=[min(r[1] for r in high),max(r[1] for r in high)]
    result["limit_raw_clocks"]=35102
    result["gen975_raw_clocks_from_seal"]={"eager_D0_ready":[r[5] for r in samples[975]],
                                           "eager_last_D2":samples[975][-1][8],
                                           "late_last_D2":backlog[975][-1][8],
                                           "eager_wire_bytes":sum(r[3]+3 for r in samples[975])}
    result["guards"]={name:verified_log(guards/(name+".log"),marker) for name,marker in [
        ("prefix_stop","PASS1194 STOP after tentative D2"),
        ("next_capture","PASS1190 successor capture"),("cancel_queue","PASS1190 early D3"),
        ("damage_ring","PASS1191 damaged END"),("stop_write","PASS1191 STOP during SRAM write"),
        ("guard1","PASS1187 guard"),("guard2","PASS1187 guard"),("guard3","PASS1187 guard"),
        ("guard4","PASS1187 guard"),("guard5","PASS1191 independent")]}
    for folder,key in [(early,"eager_series"),(late,"late_series")]:
        result["guards"][key]=verified_log(folder/"phase0.log","PASS1187 71 generations and STOP full recovery")
    result["guards"]["invalid_successor"]=verified_log(discard/"sim.log","PASS1194")
    result["guards"]["frame_query"]=verified_log(port/"sim.log","PASS1194 early frame port")
    result["guards"]["old_bindings"]=verified_log(held/"held.log","PASS1192 14 consecutive captures")
    result["rtl_sha256"]={name:file_hash(fit/"inputs"/(name+".sv")) for name in (
        "nes_native_compact181","nes_native_frame201","nes_native_export203","nes_native_spi165",
        "nes_native_queue1191","nes_e0_store1194","nes_row_cart1187")}
    timing=json.loads(timing_report.read_text(encoding="utf-8"))
    expected_files={"blocks0.txt", "capture-ready0.txt", "d1.hex", "durations0", "durations1",
                    "returns0.txt", "input-timing", "journal0.txt", "journal1.txt", "seal-times0.txt"}
    for label,folder in (("eager",early), ("backlog",late)):
        expected=timing["input_bindings"][label]
        if set(expected)!=expected_files:
            raise ValueError(f"Incomplete timing inputs for {label}")
        for name,expected_sha in expected.items():
            if file_hash(folder/name)!=expected_sha:
                raise ValueError(f"Final-board and ARM/65816 inputs differ for {label}/{name}")
    result["verified_timing_input_files"]=2*len(expected_files)
    result["timing_report_sha256"]=file_hash(timing_report)
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("reference","early","late","held","frame_port","fit","guards","discard","timing_report","output"):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    summary=report(a.reference,a.early,a.late,a.held,a.frame_port,a.fit,a.guards,a.discard,a.timing_report)
    a.output.write_bytes((json.dumps(summary,indent=2)+"\n").encode())
