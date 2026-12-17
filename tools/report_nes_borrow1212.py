# SPDX-License-Identifier: MIT
"""Compare the 1212 shared SRAM queue and consumer against the 1211 fast receiver."""
import json
import re
import sys
import tempfile
from pathlib import Path
from build_nes_borrow1212 import borrowed
from report_nes_sram1211 import prepare,audit,BASE,P,ROOT,digest,load,placement,rows
from test_nes_stream1206 import collect


def report(board,sim_board,cap,wire,timed,cpu,rtl,generate=borrowed,wire_id=1212):
    old=json.loads((ROOT/"analysis/nes-window1211.json").read_text())
    ref=json.loads((ROOT/"analysis/nes-window1210.json").read_text())
    build=(board/"compile.log").read_text(errors="replace")
    assert "Reading SDC File" in build and "Read_sdc failed" not in build
    assert "Found combinational loop" not in build
    with tempfile.TemporaryDirectory() as tmp:
        stage=Path(tmp)/"stage"
        generate(stage)
        sim_inputs=sim_board/"inputs" if (sim_board/"inputs").is_dir() else sim_board
        for src in stage.iterdir():
            if not src.is_file():
                continue
            assert digest(src)==digest(board/"inputs"/src.name),src.name
            # Only the wire test compiles the two SPI units. Capture can
            # run alongside the final raw serializer edit.
            if src.suffix==".sdc" or (wire_id==1213 and src.name in (
                    "nes_geometry_sender653.sv","nes_native_spi165.sv")):
                continue
            assert digest(src)==digest(sim_inputs/src.name),src.name
        replica=Path(tmp)/"timed"
        prepare(cap,replica)
        for name in ("stream.txt","observed.json"):
            assert digest(replica/name)==digest(timed/name)
    guards=(cap/"guards.log").read_text()
    for marker in ("PASS1211 rows","PASS1211 corrupt history","PASS1207 guards"):
        assert marker in guards
    assert "PASS1211 stall 401 records 4812 bytes" in (wire/"stall.log").read_text()
    spi=(wire/"wire.log").read_text()
    blocks,size,stall=map(int,re.search(rf"PASS{wire_id} SPI blocks=(\d+) bytes=(\d+) wait=(\d+)",spi).groups())
    assert (blocks==5 if wire_id==1212 else blocks>5) and size>0 and stall>0 and "** Fatal:" not in spi
    traffic=json.loads((timed/"observed.json").read_text())
    timeline=traffic.pop("timing")
    traffic.pop("columns")
    prev=P/"nes-window1211"
    prior=json.loads((prev/"timed01/observed.json").read_text())["timing"]
    for k in ("queue_bytes_each_way","records","changes","history_reads","history_writes"):
        assert traffic[k]==old["traffic"][k]
    for idx,name in ((4,"release"),(6,"ready")):
        delta=[v[idx]-u[idx] for u,v in zip(prior,timeline)]
        traffic[name+"_delta_1211"]=dict(min=min(delta),max=max(delta),same=delta.count(0))
    traffic["worst_generations"]=[r[0] for r in timeline if r[4]==traffic["peak_release"]]
    current=load(cap/"collected.txt")
    prior_cap=load(prev/"cap02/collected.txt")
    traffic["identical_capture_1211"]=traffic["collected_sha256"]==old["traffic"]["collected_sha256"]
    if cpu.resolve()==(prev/"cpu02").resolve():
        assert traffic["identical_capture_1211"]
        assert digest(timed/"stream.txt")==digest(prev/"timed01/stream.txt")
    traffic["changed_prefix_times"]=sum(u[0]!=v[0] for g in current
        for u,v in zip(prior_cap[g]["W"],current[g]["W"]))
    assert all([r[1:] for r in current[g]["W"]]==[r[1:] for r in prior_cap[g]["W"]] for g in current)
    assert traffic["same_issues_as_1206"] or rtl!=BASE/"rtl01"
    phases={}
    for lead in (6,24):
        if rtl!=BASE/"rtl01":
            frames,_=collect(timed)
            assert [(g,j,t) for g,(commands,*_) in frames.items()
                    for j,(t,*_) in enumerate(commands)]==[tuple(r[:3]) for r in rows(rtl/f"timing{lead}.txt")]
        s=audit(cpu,lead,current,rtl,ref["phases"][str(lead)])
        baseline=old["fast_phases"][str(lead)]
        if cpu.resolve()==(prev/"cpu02").resolve():
            for k in ("events_sha256","dma_sha256","trace_sha256","tile_sha256"):
                assert s[k]==baseline[k]
        s["ack_delta_1211"]=s["final_ack"]-baseline["final_ack"]
        s["same_trace_as_1211"]=s["trace_sha256"]==baseline["trace_sha256"]
        assert s["min_ack_to_capture"]>0 and s["intervals"]==68 and s["latest_display_line"]<=246
        phases[lead]=s
    area=placement(board)
    before=old["area"]["board"]
    change={k:area[k]-before[k] for k in ("logic_elements","registers","comb","m9k","memory_bits")}
    units={}
    for module,v in area["inclusive_entities"].items():
        units[module]={k:x-before["inclusive_entities"][module][k] for k,x in v.items()}
    return dict(scope="905-975 collector RTL and always-ready host, recorded shared ROM issues, "
                "65816 fast-blank timing replay and access audit. Separate stalled D0-D3 RTL comparison. "
                "No live ARM, pin signoff, whole-board display or physical FPS claim.",
                traffic=traffic,phases=phases,spi=dict(blocks=blocks,bytes=size,held_host_cycles=stall),
                guards=["401-record full and wrap","STOP between map bytes","stalled borrowed word",
                        "wrong D3 generation","short D1","SRAM byte corruption","prefix and history faults",
                        "STOP during write and partial update, full reseed of both banks"],
                area=dict(board=area,change_vs_1211=change,entity_changes=units),
                sources={name:digest(board/"inputs"/name) for name in
                         ("nes_native_queue1191.sv","nes_native_mailbox165.sv","nes_native_spi165.sv",
                          "nes_history1211.sv","nes_sram1211.sv","board.sdc","cdc181.sdc","cdc576.sdc")})


if __name__=="__main__":
    root=Path(sys.argv[1])
    sim_board=root/"fit01" if (root/"fit01").exists() else root/"fit02"
    result=report(root/"fit02",sim_board,root/"cap01",root/sys.argv[2],root/"timed01",
                  Path(sys.argv[3]),Path(sys.argv[4]))
    Path(sys.argv[5]).write_bytes((json.dumps(result,indent=2)+"\n").encode())
    print(result["area"]["change_vs_1211"])
    for lead,v in result["phases"].items():
        print(lead,v["intervals"],v["latest_display_line"],v["final_ack"],v["ack_delta_1211"])
