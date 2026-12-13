# SPDX-License-Identifier: MIT
"""Audit each source admission, occupied SPI interval, receipt and physical display."""
import argparse
import json
from pathlib import Path

from report_nes_lease1185 import BLANK, CLOCK, digest, measures, rows
from replay_nes_overlap1192 import raw


def summarize(folder):
    cal=rows(folder/"input-calendar")
    events=rows(folder/"events")
    frames=[json.loads(l) for l in (folder/"arm-timeline.jsonl").read_text().splitlines()]
    if len(frames)>69:
        final=frames.pop()
        assert final["request"]["gen"]==976
    else:
        final=None
    assert len(events)==len(cal)==len(frames)==69
    public=measures(events)
    source_delay=[]
    checkpoint=[]
    borrowed=[]
    old_confirm=[]
    idle_to_first_e0=[]
    first_input_after_poll=[]
    restore_before_lead=0
    case={}
    for i,(row,s,arm) in enumerate(zip(cal,events,frames)):
        g,beam,capture,begin,release,ea,idle_start,idle_end,early,first,end_d2,d3,commit,front,checked,tile,_=row
        req,result,spi=arm["request"],arm["reply"],arm["wire"]
        assert req["gen"]==g==s[0]==907+i
        assert beam==s[1] and s[2]<s[9]<s[3] and 225<=s[4]<=246
        source_start = begin if result.get("capture_streaming") else capture
        assert source_start<=first<end_d2<=d3<commit<=front<=checked
        if result.get("capture_streaming"):
            assert front>=release and front>=result["commit"]
        assert 0<release-capture<=raw(35102)
        assert not i or begin>=cal[i-1][4]+raw(16385)
        assert i<2 or begin>=cal[i-1][5]
        assert i<2 or begin>=cal[i-2][14]
        assert req["ack"]<=result["e0"]<=ea<=result["rearm"]<=d3
        if i:
            assert s[1]+s[5]>ea, "SNES touched the new map before previous effective retire"
            old_confirm.append(result["e0"]-req["ack"])
            first_poll=next(t for op,t,*_ in spi if op=="E0")
            idle_to_first_e0.append(first_poll-req["start"])
            first_input_after_poll.append(first-first_poll)
        assert early==result["early_blocks"]
        block_count=sum(v[0]=="D1" for v in spi)
        assert block_count==sum(v[0]=="D2" for v in spi)
        if not result.get("capture_streaming"):
            assert block_count==17
        assert all(a[2]<=b[1] for a,b in zip(spi,spi[1:]))
        assert not any(v[0]=="D1" and v[1]<source_start for v in spi)
        source_delay.append(release-capture)
        restore_before_lead+=checked<=beam
        borrowed.append(early)
        checkpoint.append(commit-capture)
        case[g]=dict(capture=capture,release=release,first_D1=first,end_D2=end_d2,old_E0=result["e0"],old_EA=ea,
                     COMMIT_D2=commit,input_complete=front,row_checked=checked,publish=s[2],final_65816_ACK=s[3],early_blocks=early)
    public.update(maximum_public_line=max(r[4] for r in events),source_return_clocks=[min(source_delay),max(source_delay)],
                  first_D1_before_old_final=sum(r[9]<a["request"]["ack"] for r,a in zip(cal[1:],frames[1:])),
                  early_data_blocks=sum(borrowed),frames_with_early_blocks=sum(v>0 for v in borrowed),
                  capture_to_COMMIT_D2_range=[min(checkpoint),max(checkpoint)],old_final_to_checked_E0=[min(old_confirm),max(old_confirm)],
                  old_output_idle_to_first_E0=[min(idle_to_first_e0),max(idle_to_first_e0)],
                  first_E0_to_first_next_D1=[min(first_input_after_poll),max(first_input_after_poll)],
                  row_ready_before_65816_lead=restore_before_lead,g975_lead_minus_row_ready=cal[-1][1]-cal[-1][14],
                  missed_physical_capture_starts=(cal[-1][2]-cal[0][2])//raw(BLANK)-(len(cal)-1),
                  cold_frames=[r[0] for r in events if r[8]],wire_sha256=digest(folder/"arm-timeline.jsonl"),
                  events_sha256=digest(folder/"events"),input_sha256=digest(folder/"input-calendar"))
    if final:
        public["last_ARM_E0"]=final["reply"]["e0"]
        public["last_ARM_EA"]=final["reply"]["ea"]
        public["last_ARM_rearm"]=final["reply"]["rearm"]
        public["last_effective_ACK"]=final["reply"]["effective_ack"]
        public["until_ARM_E0"]=final["reply"]["e0"]-events[0][1]
        public["until_effective_ACK"]=final["reply"]["effective_ack"]-events[0][1]
    from report_nes_dma1191 import read_dma
    dma,_=read_dma(folder/"dma-events")
    public["g975_transfers"]=[dict(bytes=d["bytes"],kind=d["kind"],line=d["line"],
                                  start=d["start"],last_bus=d["last_bus"],end_line=d["last_line"]) for d in dma[975]]
    for index,(g,item) in enumerate(case.items()):
        receipt=(frames+[final])[index+1]
        if receipt:
            item.update(effective_ACK=receipt["reply"]["effective_ack"],valid_ARM_E0=receipt["reply"]["e0"])
    return dict(summary=public,frames=case)


def report(work,old,case_names,detailed=False):
    out={}
    for i in (1,2):
        name=f"phase{i}"
        ref=measures(rows(old/name/"events"))
        phase=out[name]=dict(old_1191=ref)
        for c in case_names:
            d=summarize(work/c/name)
            p=d["summary"]
            p["65816_phase_gate"]="boot only" if c.startswith("ready-") else "every generation"
            p["improvement_vs_1191_vblanks"]=ref["vblanks"]-p["vblanks"]
            p["improvement_vs_1191_final_ack_ms"]=1000*(ref["until_ack"]-p["until_ack"])/CLOCK
            phase[c]=d
        for c in case_names:
            reference=next((k for k in case_names if "off" in k and k.split("-")[0]==c.split("-")[0]),None)
            if reference and "stop" not in c:
                control=phase[reference]
                d=phase[c]
                timings=d["frames"]
                diffs=[control["frames"][g]["COMMIT_D2"]-r["COMMIT_D2"] for g,r in timings.items()]
                same=sum(r["capture"]==control["frames"][g]["capture"] for g,r in timings.items())
                d["vs_no_borrow"]=dict(control=reference,same_capture_epochs=same,
                    vblank_gain=control["summary"]["vblanks"]-d["summary"]["vblanks"],
                    effective_ACK_gain=control["summary"]["until_effective_ACK"]-d["summary"]["until_effective_ACK"],
                    ARM_E0_gain=control["summary"]["until_ARM_E0"]-d["summary"]["until_ARM_E0"],
                    COMMIT_D2_gain_min_max=[min(diffs),max(diffs)],COMMIT_D2_earlier=sum(v>0 for v in diffs),
                    COMMIT_D2_later=sum(v<0 for v in diffs),
                    frames_reaching_earlier_VBlank=sum(control["frames"][g]["publish"]-r["publish"]>BLANK//2 for g,r in timings.items()),
                    frames_reaching_later_VBlank=sum(r["publish"]-control["frames"][g]["publish"]>BLANK//2 for g,r in timings.items()))
        if not detailed:
            for c in case_names:
                d=phase[c];f=d.pop("frames")
                d["sample_frames"]={g:f[g] for g in (956,957,963,975)}
    return dict(phases=out,physical_NES_period_fixture_in_SNES_master=raw(BLANK),
        raw_cycle_ns=46.934,host_cycle_ns=12,ARM_hz=84000000,ARM_CPI=3,
        physical_return_budget_raw=35102,physical_return_budget_in_SNES_master=raw(35102),
        scope="Original 69 recorded contents replayed in order. Source PPU opportunities use an imposed cadence with capture completion anchored at first SNES beam-read. Skipped capture opportunities mean this does not identify the corresponding live-game pictures. ARM instructions and wire operations are executed against modeled SPI replies; other interrupt service is not timed.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("out","work","old"):p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("cases",nargs="+")
    p.add_argument("--detailed",action="store_true")
    a=p.parse_args()
    a.out.write_bytes((json.dumps(report(a.work,a.old,a.cases,a.detailed),indent=2)+"\n").encode())
