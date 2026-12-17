# SPDX-License-Identifier: MIT
"""Bind the shared-bus load, row-specialized checker, firmware and two display phases."""
from pathlib import Path
import json
import sys
import re
from report_nes_direct1215 import measure,digest,ROOT,P
from test_nes_service1217 import ROOT as run

OLD=P/"nes-window1216"


def report(root):
    prev=json.loads((ROOT/"analysis/nes-window1216.json").read_text())
    bus=root/"cap01"
    rtl=P/"nes-window1215/rtl01"
    # No new replay may borrow old tile or CPU clocks after a single change
    # to the issued slots, journal delivery, capture or SEAL times.
    for name in ["cap01/collected.txt","timed01/stream.txt","receiver.txt","direct.hex"]:
        assert digest(root/name)==digest(OLD/name),name
    logs=(bus/"capture.log").read_text()
    def events(text):
        return re.findall(r"(?:BEGIN|ARM)1214 [0-9 ]+",text)
    assert events(logs)==events((OLD/"cap01/capture.log").read_text())
    result=measure(root,bus,root/"guard01",OLD/"cpu02",rtl,paced=True,service=True)
    result["scope"]=("71 frames on capture RTL. Same input slots as 1216. Linked ARM gate, "
        "receiver, prepared scroll enqueue and E0 drain. Shared D/E pins with real sink, "
        "synthetic checked byte consumer. TIM2 countdown/NVIC modeled, linked IRQ bodies "
        "charged separately at CPI 3. Full main loop and time to plan output are excluded. "
        "Re-audit 1216 Mesen and shared ROM traces only on identical timed data. No physical FPS.")
    result["late_injections"] += [f"common STOP during record lane {i}" for i in range(12)]
    assert len(result["injection_results_mode_generation_bank_delay"])==len(result["late_injections"])==20
    assert "PASS1217 bad echo 4 missing 1 reseed 2" in (root/"echo03/guards.log").read_text()
    result["guards"].append("4 corrupt echo lanes, 1 incomplete echo, 2 full reseeds")
    area=result["area"]
    area["change_vs_1216"]={k:area["board"][k]-prev["area"]["board"][k]
                             for k in area["change_vs_1214"]}
    assert area["change_vs_1216"]["comb"]<0
    for name in ("nes_sink_spi165.sv","nes_e0_store1194.sv"):
        result["sources"][name]=digest(root/"fit01/inputs"/name)
    arm=result["arm"]
    old=prev["arm"]
    for name in ("idle_D0","wire_bytes","blocks"):
        assert arm[name]==old[name]
    for name in ("nonempty_wire_old_new","payload_cold_old_new","payload_warm_old_new"):
        arm[name][0]=old[name][1]
        assert arm[name][0]==arm[name][1]
    arm["old_instructions"]=old["total_instructions_to_last_D2"]
    arm["calls_1216"]=arm["receiver_calls"]+old["cooperative_returns"]
    arm["charged_instruction_reduction"]=arm["old_instructions"]-arm["total_instructions_to_last_D2"]
    arm["input_and_output_wire"]=arm["wire_bytes"]+arm["output_wire_bytes"]
    arm["output_sha256"]=digest(root/"output.txt")
    assert arm["charged_instruction_reduction"]>0
    assert arm["input_and_output_wire"]<288534
    assert result["traffic"]["peak_release"]<=35102
    for phase,d in result["phases"].items():
        before=prev["phases"][str(phase)]
        for key in ("events_sha256","trace_sha256","dma_sha256","tile_sha256","final_ack"):
            assert d[key]==before[key]
        d["ack_delta_1215"]=d.pop("ack_delta_control")
        d["ack_delta_1216"]=d["final_ack"]-before["final_ack"]
        assert d["meets_target"] and d["ack_delta_1215"]<0
    return result


if __name__=="__main__":
    data=report(run)
    Path(sys.argv[1]).write_bytes((json.dumps(data,indent=2)+"\n").encode())
    print(data["area"]["change_vs_1216"])
    print(data["arm"]["total_instructions_to_last_D2"],data["arm"]["service_budget"])
    for lead,s in data["phases"].items():
        print(lead,s["intervals"],s["latest_display_line"],s["final_ack"],s["ack_delta_1215"])
