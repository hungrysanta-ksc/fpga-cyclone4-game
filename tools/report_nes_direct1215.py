# SPDX-License-Identifier: MIT
"""Check the coupled 1215 capture, pin traffic, independent map and display replay."""
import json
import re
import sys
import tempfile
from pathlib import Path
from build_nes_direct1215 import direct
from test_nes_direct1215 import schedule,ELF as CANDIDATE,WIRE as ORIGINAL,read_blocks
import verify_nes_wait1214 as verify
from report_nes_sram1211 import (audit,block_cost,collect,digest,load,placement,prepare,
                                 rows,BLANK,P,ROOT)


def span(values):
    xs=list(values)
    return [min(xs),max(xs)]


def negatives(packets,elf=CANDIDATE):
    from test_nes_input1195 import Receiver,reset
    tests=[]
    for case in ("control","crc","token","late_header","generation","zero_groups",
                 "multiple_palettes","exception","mixed_map"):
        cpu=Receiver(elf)
        reset(cpu)
        cpu.gen=907
        cpu.blocks=packets[907].copy()
        cpu.retired=cpu.prepared=False
        data=bytearray(cpu.blocks[0])
        if case in ("crc","token"):
            cpu.spoil=case
        elif case=="late_header":
            data[5]=0x34
        elif case=="generation":
            data[15]^=1
        elif case=="zero_groups":
            data[18]&=3
        elif case=="multiple_palettes":
            data[19]=data[19]&15|32
        elif case=="exception":
            data[22]|=16
        elif case=="mixed_map":
            data=data[:12]+packets[905][0][12:14]+data[2:4]+bytes(8)+data[12:24]
        cpu.blocks[0]=bytes(data)
        ok=cpu.poll()
        if case=="token" and ok:
            ok=cpu.poll()
        assert ok==(case=="control"),(case,ok)
        tests.append(case)
    return tests


def measure(root,bus,wire,cpu,rtl,paced=False,service=False,shared=False):
    if shared:
        assert service
    if service:
        assert paced
        from build_nes_service1217 import compact as generate
        from test_nes_service1217 import pace,ELF as elf
        from verify_nes_service1217 import validate
        if shared:
            from build_nes_service1218 import shared as generate
        pace.ELF=elf
        host=pace.schedule
    elif paced:
        from build_nes_paced1216 import borrow as generate
        from test_nes_paced1216 import schedule as host,ELF as elf
        from verify_nes_paced1216 import validate
    else:
        generate,host,elf,validate=direct,schedule,CANDIDATE,verify.validate
    fit=root/("fit01" if paced else "fit02")
    inputs=fit/"inputs"
    prev=json.loads((ROOT/"analysis/nes-window1214.json").read_text())
    first=json.loads((ROOT/"analysis/nes-window1210.json").read_text())
    board=placement(fit)
    prior=prev["area"]["board"]
    area=dict(board=board,change_vs_1214={k:board[k]-prior[k] for k in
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
    late=(wire/"late.log").read_text()
    cases=20 if paced else 8
    assert f"PASS1215 late {cases} cold {2*cases+2}" in late and "** Fatal:" not in late
    faults=re.findall(r"LATE1215 (\d+) (\d+) (\d+) (\d+)",late)
    assert [int(x[0]) for x in faults]==list(range(cases))
    timing=root/"timed01"
    # The pin replay drives the frame module directly; the later wrapper
    # changes are exercised by the separate late-fault bench and full build.
    if (root/"stage02").is_dir():
        changed={src.name for src in (root/"stage02").glob("*.sv") if digest(src)!=digest(inputs/src.name)}
        assert not changed-{"nes_native_capture201.sv","nes_live_joint.sv","fxpak_nes_screen137_top.sv"}
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        generate(tmp/"stage")
        for src in (tmp/"stage").iterdir():
            if src.is_file():
                assert digest(src)==digest(inputs/src.name),src.name
        host(tmp)
        assert digest(tmp/"direct.hex")==digest(root/"direct.hex")
        assert digest(tmp/"receiver.txt")==digest(root/"receiver.txt")
        prepare(bus,tmp/"timing")
        for name in ("stream.txt","observed.json"):
            assert digest(tmp/"timing"/name)==digest(timing/name)
    log=(bus/"capture.log").read_text()
    assert "PASS1207 capture" in log and "** Fatal:" not in log
    counts=list(map(int,re.search(r"PASS1214 ARM (\d+) (\d+) (\d+)",log).groups()))
    verify.WIRE=root/"direct.hex"
    verify.CANDIDATE=elf
    packets=read_blocks(verify.WIRE)
    old_packets=read_blocks(ORIGINAL)
    assert counts[0]==sum(map(len,packets.values())) and counts[1]>8*counts[2]
    if shared:
        from replay_nes_service1218 import SLOT
        arm=validate(root,log,SLOT)
    else:
        arm=validate(root,log)
    arm["receiver_cases"]=negatives(packets,elf)
    def payload(stream,first):
        return sum(len(b) for g,page in stream.items() if (g<907)==first for b in page)
    old_arm=prev["arm"]
    arm["nonempty_wire_old_new"]=[old_arm["wire_bytes"]-8*old_arm["idle_D0"],counts[1]-8*counts[2]]
    link=elf.parents[2] if shared else root
    arm["link"]=json.loads((link/("link02" if service else "link01")/"link.json").read_text())["candidate"]
    assert arm["link"]["free"]>=0
    arm["payload_cold_old_new"]=[payload(s,True) for s in (old_packets,packets)]
    arm["payload_warm_old_new"]=[payload(s,False) for s in (old_packets,packets)]
    start={int(g):int(at) for g,at in re.findall(r"BEGIN1214 (\d+) (\d+)",log)}
    assert len(start)==71 and all(start[g+1]-start[g]==BLANK for g in range(907,975))
    transfers=[tuple(map(int,r)) for r in re.findall(r"ARM1214 (\d+) (\d+) (\d+) (\d+) (\d+)",log)]
    d3={g:t for g,j,op,t,end in transfers if op==211}
    commit={g:end for g,j,op,t,end in transfers if op==210 and j==len(packets[g])-1}
    assert len(commit)==len(d3)==71
    cap=load(bus/"collected.txt")
    armed={g:start[g]+cap[g]["E"][0][1] for g in start}
    for g in start:
        assert start[g]+cap[g]["E"][0][2] < d3[g] < commit[g]
    arm.update(blocks=counts[0],wire_bytes=counts[1],idle_D0=counts[2],
               receiver_elf=digest(elf),payload_sha256=digest(verify.WIRE),
               schedule_sha256=digest(root/"receiver.txt"),clock_MHz=84,cycles_per_instruction=3,
               spi_half_period_ns=192,setup_hold_gap_ns=[200,200,2000],
               commit_D2_after_seal=span(commit[g]-armed[g] for g in start if g>=907))
    traffic=json.loads((timing/"observed.json").read_text())
    timeline=traffic.pop("timing")
    traffic.pop("columns")
    old=json.loads((P/"nes-window1214/timed01/observed.json").read_text())["timing"]
    for k in ("history_reads","history_writes","changes"):
        assert traffic[k]==prev["traffic"][k]
    assert traffic["records"]==4138+2*240 and traffic["queue_bytes_each_way"]==12*traffic["records"]
    traffic["omitted_map_words"]=69*957
    traffic["previous_queue_bytes_each_way"]=prev["traffic"]["queue_bytes_each_way"]
    traffic["worst_generations"]=[r[0] for r in timeline if r[4]==traffic["peak_release"]]
    traffic["export_conflicts"]=sum(r[2] for r in timeline)
    traffic["release_range"]=span(r[4] for r in timeline)
    traffic["ready_delta_1214"]=span(r[6]-u[6] for r,u in zip(timeline,old) if r[0]>=907)
    assert traffic["peak_release"]<=35102 and traffic["peak_records"]<401
    frames,_=collect(timing)
    issues=[(g,j,at) for g,(commands,*_) in frames.items() for j,(at,*_) in enumerate(commands)]
    phases={}
    for lead in (6,24):
        assert issues==[tuple(r[:3]) for r in rows(rtl/f"timing{lead}.txt")]
        if paced:
            baseline=json.loads((ROOT/"analysis/nes-window1215.json").read_text())["phases"][str(lead)]
        else:
            control=root/"cpu01"
            path=f"s1-p{lead}-c1"
            assert cpu!=control and digest(control/path/"inputs.json")==digest(cpu/path/"inputs.json")
            baseline=audit(control,lead,cap,rtl,first["phases"][str(lead)])
        stats=audit(cpu,lead,cap,rtl,first["phases"][str(lead)])
        for k in ("map_bus","tile_bus","palette","oam"):
            assert stats[k]==baseline[k]==prev["phases"][str(lead)][k]
        label="control_1215" if paced else "control_1214_receiver"
        stats[label]={k:baseline[k] for k in
              ("intervals","latest_display_line","final_ack","trace_sha256","events_sha256")}
        stats[label]["ack_delta_1214"]=baseline["final_ack"]-prev["phases"][str(lead)]["final_ack"]
        stats["ack_delta_control"]=stats["final_ack"]-baseline["final_ack"]
        events=rows(cpu/f"s1-p{lead}-c1/events")
        stats["display_to_ack_clocks"]=span(e[7]-e[6] for e in events)
        assert all(e[6]<e[7] and 225<=e[8]<=246 for e in events)
        assert stats["display_to_ack_clocks"][1]<236
        ack={e[0]:e[7]-e[2]+armed[e[0]] for e in events}
        assert stats["frames"]==69 and stats["min_ack_to_capture"]>0
        delta=stats["final_ack"]-prev["phases"][str(lead)]["final_ack"]
        stats.update(ack_delta_1214=delta,
                     min_prior_display_ack_to_D3=min(d3[g]-ack[g-1] for g in range(908,976)),
                     commit_D2_after_display_ack=span(commit[g]-ack[g] for g in ack),
                     commit_later_than_ack=sum(commit[g]>ack[g] for g in ack))
        stats["min_display_ack_to_next_seal"]=min(armed[g+1]-ack[g] for g in range(907,975))
        assert stats["min_prior_display_ack_to_D3"]>0 and stats["min_display_ack_to_next_seal"]>0
        stats["meets_target"]=stats["intervals"]==68 and stats["latest_display_line"]<=246 and delta<=0
        assert {int(k):v for k,v in stats["gap_histogram"].items()}=={1:68}
        assert stats["meets_target"] and stats["commit_later_than_ack"]==69
        phases[lead]=stats
    # Exhaust the low-byte test for both short and long fields.
    for limit in range(226,247):
        for line in range(314):
            assert (225 <= line < limit)==(225 <= (line & 255) < limit)
    return dict(scope="Collected 71 PPU stimuli with queue, SRAM, live SPI pins and D3 mailbox. "
                f"Linked {1216 if paced else 1215} receiver gaps plus idle polls, checked again with busy replies. "
                "Direct 65816 display replay uses separate FPGA history checks and does not await ARM COMMIT. "
                "Individual side DMA admits low beam bytes 225..limit-1 after STAT78. Channel 4, live checks and X/Y echo unchanged. "
                "Not a full live firmware, output SPI/IRQ, physical timing or FPS test.",
                traffic=traffic,arm=arm,phases=phases,area=area,
                late_injections=["STOP before echo ACK","STOP after ACK","short D1","stale D3",
                                 "negative D3 with ABORT","bad final D2",
                                 "STOP while COMMIT queued","SRAM corruption in queued END"],
                injection_results_mode_generation_bank_delay=faults,
                guards=["independent payload, ordered reads and mirror",
                        "401 records full and wrap, damaged SRAM", f"{2*cases+2} complete 4096-byte reseeds"],
                sources={name:digest(inputs/name) for name in sorted(set(prev["sources"])|
                  {"nes_native_capture201.sv","nes_live_joint.sv","fxpak_nes_screen137_top.sv",
                   "nes_native_frame201.sv","nes_port1207.sv","nes_window1207.sv","nes_split1204.sv"})})


if __name__=="__main__":
    root,cap,wire,cpu,rtl,output=map(Path,sys.argv[1:])
    result=measure(root,root/cap,root/wire,root/cpu,rtl)
    output.write_bytes((json.dumps(result,indent=2)+"\n").encode())
    print(result["area"]["change_vs_1214"],result["arm"])
    for lead,s in result["phases"].items():
        print(lead,s["intervals"],s["latest_display_line"],s["final_ack"],s["ack_delta_1214"])
