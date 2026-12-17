# SPDX-License-Identifier: MIT
"""Bind identical inputs and checked display traces to changed first-D0 pacing."""
import json
import re
import sys
from pathlib import Path
from report_nes_direct1215 import measure, digest, load, span, ROOT, P
from report_nes_sram1211 import audit
from verify_nes_wait1214 import infer, wire

OLD=P/"nes-window1215"


def strobes(folder):
    calls={}
    for line in (folder/"dma-events").read_text().splitlines():
        g,op,_,_,*data=line.split()
        if op=="begin":
            calls.setdefault(int(g),[]).append(tuple(map(int,data)))
    return calls


def compare(root,bus,guards,cpu,rtl):
    prev=json.loads((ROOT/"analysis/nes-window1215.json").read_text())
    assert digest(root/"direct.hex")==prev["arm"]["payload_sha256"]
    stream=root/"timed01/stream.txt"
    # No borrowing a shared-ROM replay after a change in slot issue clocks.
    if rtl.resolve()==(OLD/"rtl01").resolve():
        assert digest(stream)==digest(OLD/"timed01/stream.txt")
    new=load(bus/"collected.txt")
    old=load(OLD/"cap02/collected.txt")
    same=True
    shifts=[]
    changed=0
    for g in range(907,976):
        for op in ("M","O","W"):
            same &= new[g][op]==old[g][op]
        assert new[g]["M"]==old[g]["M"] and new[g]["O"]==old[g]["O"]
        changed+=new[g]["W"]!=old[g]["W"]
        for u,v in zip(new[g]["W"],old[g]["W"],strict=True):
            assert u[1:]==v[1:]
            if u[0]!=v[0]:
                shifts.append(u[0]-v[0])
        # The source-free tick is independently checked and is not consumed
        # by the 65816. Require identical seal, slot finish and closure times.
        same &= all(new[g]["E"][0][k]==old[g]["E"][0][k] for k in (0,1,3,4))
    assert cpu.resolve()!=(OLD/"cpu02").resolve()
    result=measure(root,bus,guards,cpu,rtl,paced=True)
    result.update(display_replay_reused=False,identical_display_inputs=same)
    result["late_injections"] += [f"common STOP during record lane {i}" for i in range(12)]
    assert len(result["injection_results_mode_generation_bank_delay"])==len(result["late_injections"])
    area=result["area"]
    area["change_vs_1215"]={k:area["board"][k]-prev["area"]["board"][k]
                             for k in area["change_vs_1214"]}
    assert area["change_vs_1215"]["comb"]<0
    traffic=result["traffic"]
    traffic.update(changed_ready_frames=changed,changed_record_ticks=len(shifts),
                   record_tick_change=span(shifts) if shifts else [0,0])
    traffic["previous_queue_bytes_each_way"]=prev["traffic"]["queue_bytes_each_way"]
    assert traffic["queue_bytes_each_way"]==traffic["previous_queue_bytes_each_way"]
    arm=result["arm"]
    for key in ("payload_cold_old_new","payload_warm_old_new","nonempty_wire_old_new"):
        arm[key][0]=prev["arm"][key][1]
        assert arm[key][0]==arm[key][1]
    for key in ("wire_bytes","idle_D0"):
        arm[key+"_delta_1215"]=arm[key]-prev["arm"][key]
        assert arm[key+"_delta_1215"]<0
    assert arm["wire_bytes_delta_1215"]==8*arm["idle_D0_delta_1215"]
    arm["poll_wire_clocks_saved"]=round(-arm["idle_D0_delta_1215"]*wire(8))
    arm["poll_wire_ms_saved"]=round(arm["poll_wire_clocks_saved"]/21477.272,3)
    arm["instructions_delta_1215"]=arm["total_instructions_to_last_D2"]-prev["arm"]["total_instructions_to_last_D2"]
    assert arm["instructions_excluding_deferred_calls"]>0
    assert arm["empty_by_block_1215_1216"][0]["first"]==27770
    arm["gate_scope"]=("Tight back-to-back receiver calls at CPI 3. Counts include all calls "
                       "returning without a transaction. Other main-loop work, IRQ and output SPI not executed.")
    def arm_times(folder,source):
        log=(source/"capture.log").read_text()
        starts={int(g):int(t) for g,t in re.findall(r"BEGIN1214 (\d+) (\d+)",log)}
        events,_,_=infer(folder,log)
        commits={g:end-starts[g] for g,_,op,_,end in events if op==210}
        return starts,commits
    start,a=arm_times(OLD,OLD/"cap02")
    now,b=arm_times(root,bus)
    assert start==now
    arm["commit_delta_1215"]=span(b[g]-a[g] for g in range(907,976))
    ref=json.loads((ROOT/"analysis/nes-window1210.json").read_text())
    control=root/"cpu01"
    result["scope"]+=" One beam test admits adjacent single tile and OAM runs with combined budget. STOP is sampled before both DMA strobes."
    for phase,d in result["phases"].items():
        d["ack_delta_1215"]=d.pop("ack_delta_control")
        assert d["ack_delta_1214"]<0
        path=f"s1-p{phase}-c1"
        assert cpu.resolve()!=control.resolve()
        assert digest(control/path/"inputs.json")==digest(cpu/path/"inputs.json")
        base=audit(control,phase,new,rtl,ref["phases"][str(phase)])
        for k in ("map_bus","tile_bus","oam","palette"):
            assert base[k]==d[k]
        starts=strobes(cpu/path)
        assert starts==strobes(control/path)
        d["tile_oam_pairs"]=[g for g,v in starts.items()
                             if [r[2] for r in v if r[0]==4]==[24,4]]
        assert 975 in d["tile_oam_pairs"]
        d["unpaired_1216"]={k:base[k] for k in ("final_ack","intervals","latest_display_line",
                                               "events_sha256","dma_sha256")}
        d["ack_delta_unpaired"]=d["final_ack"]-base["final_ack"]
        assert d["ack_delta_1215"]<=0
    return result


if __name__=="__main__":
    root,bus,guards,cpu,rtl,output=map(Path,sys.argv[1:])
    result=compare(root,root/bus,root/guards,cpu,rtl)
    output.write_bytes((json.dumps(result,indent=2)+"\n").encode())
    print(result["area"]["change_vs_1215"])
    for lead,s in result["phases"].items():
        print(lead,s["intervals"],s["latest_display_line"],s["final_ack"],s["ack_delta_1215"])
