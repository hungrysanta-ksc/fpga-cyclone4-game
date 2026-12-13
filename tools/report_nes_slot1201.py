"""Check the 1201 same-capture comparisons and report the 975 deadline separately."""
import argparse
import hashlib
import subprocess
import json
from pathlib import Path

from nes_input_oracle1192 import compiler
from report_nes_lease1185 import BLANK, CLOCK, digest, rows
from report_nes_producer1198 import journal


def read(path):
    return json.loads(path.read_text())


def trace(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def build_cost(path, work, name):
    gcc = compiler()
    size = subprocess.check_output([gcc.with_name("arm-none-eabi-size.exe"), path/"output.elf"])
    text, data, bss = map(int, size.splitlines()[1].split()[:3])
    obj = work/(name+"-stack.o")
    subprocess.run([gcc,"-mcpu=cortex-m4","-mthumb","-Os","-fno-builtin","-nostdlib",
                    "-ffunction-sections","-fdata-sections","-DNES_ROW_CARRY1188","-fstack-usage",
                    "-c",path/"nes_planner211.c","-o",obj],check=True)
    stack = {}
    for line in obj.with_suffix(".su").read_text(encoding="utf-8",errors="replace").splitlines():
        symbol, size, kind = line.split("\t")
        stack[symbol.rsplit(":",1)[-1]] = int(size)
    return dict(text=text,data=data,bss=bss,planner_translation_unit_stack_bytes=stack)


def phase_result(control, candidate, staged):
    a, b = [rows(p / "events") for p in (control, candidate)]
    ac, bc = [rows(p / "input-calendar") for p in (control, candidate)]
    assert [r[0] for r in a] == [r[0] for r in b] == list(range(907, 976))
    assert [r[2] for r in ac] == [r[2] for r in bc]
    ta, tb = [trace(p / "arm-timeline.jsonl") for p in (control, candidate)]
    assert tb[-1]["reply"]["last_history_retired"]
    skew = 0
    for frame, request, nxt, calendar, record in zip(b, tb[:-1], tb[1:], bc, staged, strict=True):
        r = request["reply"]
        assert frame[0] == record["gen"] == calendar[0] == r["gen"]
        assert 225 <= frame[4] <= 246
        assert r["commit_d2"] <= r["planner_start"] <= r["first_output"] <= r["exit_clock"] <= frame[3]
        assert nxt["request"]["start"] >= r["exit_clock"] and calendar[13] == r["first_output"]
        e, f = r["output_events"], record["events"]
        assert [i[:2] for i in e] == [i[:2] for i in f]
        skew = max(skew, *(abs((i[k]-e[0][2])-(j[k]-f[0][2]))
                           for i,j in zip(e,f) for k in (2,3)))
    assert skew <= 1
    def gaps(seq):
        return [round((v[2]-u[2])/BLANK) for u,v in zip(seq,seq[1:])]
    refs = [t[-2]["reply"] for t in (ta,tb)]
    # Upper bound on the end of scanline 246 three VBlanks after 974.
    # The within-line phase of the recorded 974 publish can only loosen it.
    deadline_upper = b[-2][2] + 3*BLANK + (247-b[-2][4])*1364
    return dict(interval_sum=[sum(gaps(s)) for s in (a,b)], interval_count=len(b)-1,
                last_interval=[gaps(s)[-1] for s in (a,b)],
                publish_line=[s[-1][4] for s in (a,b)],
                last_publish_clock=[s[-1][2] for s in (a,b)],
                preceding_publish_gain=a[-2][2]-b[-2][2],
                cpu_final_ack_gain=a[-1][3]-b[-1][3],
                arm_valid_e0_gain=ta[-1]["reply"]["e0"]-tb[-1]["reply"]["e0"],
                capture=bc[-1][2], commit_D2=[r["commit_d2"] for r in refs],
                first_E9_after_entry=[r["first_output"]-r["planner_start"] for r in refs],
                first_E9_after_commit_D2=[r["first_output"]-r["commit_d2"] for r in refs],
                first_E9_after_third_blank_246_upper=refs[1]["first_output"]-deadline_upper,
                all_publish_line_range=[min(r[4] for r in b),max(r[4] for r in b)],
                capture_sha256=hashlib.sha256(str([r[2] for r in bc]).encode()).hexdigest(),
                events_sha256=digest(candidate/"events"), rtl_replay_skew=skew)


def report(work, out):
    ref = work.parent / "nes-bridge1200"
    rtl = work / "rtl"
    staged = trace(work/"arm/schedule.jsonl")
    phases = {}
    recovery = {}
    for phase in ("phase1","phase2"):
        phases[phase] = phase_result(ref/"exact-raw"/phase,work/"normal"/phase,staged)
        stop = work/"stop"/phase
        events = rows(stop/"events")
        assert len(events)==69 and all(225<=e[4]<=246 for e in events)
        full = [(e[0],e[4]) for e in events if e[8]]
        assert [g for g,line in full]==[916,917]
        faults = [r["request"]["gen"] for r in trace(stop/"arm-timeline.jsonl") if r["reply"].get("full_required")]
        assert faults==[917]
        recovery[phase] = dict(full=full,delta_resumes=918)
    ref_slots = (work/"base-slots.bin").read_bytes()
    assert ref_slots == (work/"candidate-slots.bin").read_bytes()
    calls = read(work/"candidate-calls.json")
    prof = {}
    for variant in ("base","candidate"):
        counter = read(work/(variant+"-profile.json"))
        prof[variant] = {k:counter.get(k,[0,0]) for k in ("current","retained","allocate")}
        assert sum(x[0] for x in counter.values()) == 974-read(work/(variant+"-calls.json"))["975"][1]
    releases = [r[-1] for r in rows(rtl/"input-timing") if r[0]>=907]
    assert len(releases)==69 and max(releases)<=35102
    assert rows(rtl/"durations0")==rows(rtl/"durations1")
    for i in (0,1):
        assert journal(rtl/f"journal{i}.txt")==journal(ref/"raw-rtl"/f"journal{i}.txt")
    names = ["partial_e1","prefix_stop","next_capture","cancel_queue","damage_ring","stop_write",
             *("guard"+str(n) for n in range(1,6))]
    assert all("PASS" in (rtl/(name+".log")).read_text() for name in names)
    result=dict(stage=1201,baseline="1200 raw",cpi=3,clock=CLOCK,phases=phases,recovery=recovery,
                measured_slot_calls_and_instructions=prof,
                memo_hits_975=calls["975"][1],all_slot_decisions=sum(n for n,_ in calls.values()),
                all_memo_hits=sum(h for _,h in calls.values()),
                slot_order_sha256=digest(work/"base-slots.bin"),source_return_range=[min(releases),max(releases)],
                rtl_negative_checks=names,input_faults=read(work/"faults.json"),
                require_both_phases=all(p["last_interval"]==[4,3] and p["interval_sum"][1]<p["interval_sum"][0]
                    and min(p["arm_valid_e0_gain"],p["cpu_final_ack_gain"])>0 for p in phases.values()),
                elf_sha256=digest(work/"arm/output.elf"))
    single=work.parent/"nes-slot1201-single"
    single_staged=trace(single/"arm/schedule.jsonl")
    result["single_entry_control"] = dict(timing_source="1200 suffix RTL, changed ARM; sensitivity only",
        phases={p:phase_result(ref/"exact-raw"/p,single/"pilot"/p,single_staged) for p in phases})
    result["build_cost"] = [build_cost(ref/"raw02",work,"base"),build_cost(work/"arm",work,"candidate")]
    out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(phases))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("work",type=Path)
    p.add_argument("out",type=Path)
    args=p.parse_args()
    report(args.work,args.out)
