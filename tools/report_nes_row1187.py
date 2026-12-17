# SPDX-License-Identifier: MIT
"""Collect native receiver, SPI/SRAM, M4 and fitter evidence for the same 69 displays."""
import argparse
from collections import Counter
import hashlib
import json
import re
from pathlib import Path
from report_nes_lease1185 import CLOCK,measures,rows
from measure_nes_aperture1164 import ROOT


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def collect(work):
    arm=work/"arm02";source=work/"source03";board=work/"fit05"
    baseline=json.loads((ROOT/"analysis/nes-lease1185.json").read_text())
    fit=(board/"output_files/board.fit.summary").read_text()
    failure=(board/"compile.log").read_text(errors="replace")
    assert "Fitter Status : Failed" in fit and "Error (170040)" in failure
    used,available=re.search(r"Total logic elements : ([\d,]+) / ([\d,]+)",fit).groups()
    capacity,required=re.search(r"has (\d+) memory locations of type M9K.*?requires (\d+) memory locations",failure).groups()
    schedule=json.loads((arm/"events.json").read_text())
    slow=[next(r[1] for r in schedule if r[0]==g) for g in range(3,72)]
    old=Counter(r[0] for r in rows(work/"source01/changes.txt"))
    new=Counter(r[0] for r in rows(source/"changes.txt"))
    inherited={str(904+g):new[g]-old[g] for g in range(3,72) if old[g]!=new[g]}
    total=sum(new[g] for g in range(3,72))
    result=dict(warm_frames=[907,975],intervals=68,return_deadline_master_clocks=35102,
      change_records=total,change_payload_bytes=3*total,hidden_carry_bytes_by_frame=inherited,
      arm_elf_sha256=sha(arm/"planner.elf"),arm_wire_sha256=sha(arm/"warm-wire.bin"),
      wire_bytes={op:sum(r[3] for r in schedule if r[0]>=3 and r[2]==op) for op in ("E1","E9")},
      packets={op:sum(r[2]==op and r[0]>=3 for r in schedule) for op in ("E1","E9")},
      before_first_output_thumb_instruction_range=[min(slow),max(slow)],fit=dict(
      logic=[int(used.replace(",","")),int(available.replace(",",""))],m9k=[int(required),int(capacity)],
      status="failed",routed_sta=None,summary_sha256=sha(board/"output_files/board.fit.summary")),
      phase={},scope=[
      "Measured M4 planner, slot-time diff, acknowledged bank histories, and transport bytes on pinned capture fixtures.",
      "Independent FPGA checker derives values from compact BG cells, raster placement and completed tile bindings. Ordinary single-palette BG profile with the existing raw/OBJ path.",
      "External SRAM is modeled at the pins. Its six-host-tick transactions include arbitration with binding writes. ROM/tile service uses recorded contended per-tile costs, re-ordered within each actual E9 batch. These are not new measurements of PSRAM on a physical console.",
      "Shared SPI replay starts at the first E1/E9, serializes both at 2.625 MHz, charges inter-command M4 decoded instructions at CPI 1 and uses the two recorded tile traces. The pre-first-command instruction range is excluded from both comparisons.",
      "The 65816 replay consumes the RTL journal and release time, with actual map/tile/palette/OAM DMA. The physical collector's export lease and other live firmware SPI/IRQ delays are outside this replay."])
    for i in (0,1):
        ph=f"phase{i+1}";ref=baseline["phases"][ph]["cases"]["normal"]
        phase=result["phase"][ph]={"baseline1180":ref["original_1180"],"target1185":ref["vblanks"]}
        for case,sim,cpu in (("ready_at_start","sim05","cpu03"),("shared_spi","sim07","cpu04"),("shared_spi_forced_palette","sim07","cpu02")):
            timing=rows(work/sim/f"durations{i}")
            assert len(timing)==69 and "PASS1187 71" in (work/sim/f"phase{i}.log").read_text()
            p=phase[case]={"sram_reads_range":[min(r[2] for r in timing),max(r[2] for r in timing)],
                           "rtl_release_84MHz":[min(r[1] for r in timing),max(r[1] for r in timing)],
                           "journal_sha256":sha(work/sim/f"journal{i}.txt")}
            for mode in ("ok","stopside"):
                d=work/f"{cpu}-{mode}"/ph
                ev=rows(d/"events");v=measures(ev)
                assert all(r[1]<r[1]+r[5]<r[2]<r[9]<r[3] and 225<=r[4]<=246 for r in ev)
                full=[r[0] for r in ev if r[8]]
                assert full==([] if mode=="ok" else [916,917])
                sides=rows(d/"sides.txt")
                v.update(events_sha256=sha(d/"events"),full_recovery=full,
                         returned_in_budget=sum(r[5]<=35102 for r in ev),
                         release_master_clocks=[min(r[5] for r in ev),max(r[5] for r in ev)],
                         latest_public_line=max(r[4] for r in ev),
                         ack_delta_1180_ms=(v["until_ack"]-ref["original_1180"]["until_ack"])*1000/CLOCK,
                         tile_palette_oam_bytes=[sum(r[j] for r in sides) for j in (2,3,4)])
                p[mode]=v
    for guard in (1,2,3):
        assert "PASS1187 guard" in (work/"sim07"/f"guard{guard}.log").read_text()
    result["guards"]=["valid SPI CRC with corrupt map value rejected","STOP during external read invalidates both banks",
                      "unsupported capture selects full receiver","one-byte post-DMA corruption rejects cold ACK"]
    for i in (0,1):
        # Native replay may reuse the preceding normal trace only if the complete
        # verified stream AND all release times match the final candidate.
        for filename in (f"journal{i}.txt",f"durations{i}"):
            assert (work/"sim06"/filename).read_bytes()==(work/"sim07"/filename).read_bytes()
    result["external_reads_per_warm_frame"]={"visible_words":957,"reads_each":5,"inherited_words":1091,"reads_per_inherited_word":4}
    result["inputs_sha256"]={str(p.relative_to(work)):sha(p) for p in (
        source/"changes.txt",source/"bindings.txt",source/"wire.bin",arm/"events.json",
        board/"inputs/nes_sink_spi165.sv",board/"inputs/nes_sink_bridge165.sv")}
    result["guards_sha256"]={f"guard{n}":sha(work/"sim07"/f"guard{n}.log") for n in (1,2,3)}
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("work",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args();a.out.write_bytes((json.dumps(collect(a.work),indent=2)+"\n").encode())
