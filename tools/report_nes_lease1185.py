# SPDX-License-Identifier: MIT
"""Reconcile normal, control and recovery runs with the original 1180 time origin."""
import argparse
import hashlib
import json
from pathlib import Path

from measure_nes_aperture1164 import ROOT
from receiver_nes1185 import image

CLOCK=21477272
BLANK=357368
MODES=("normal","palette","prior","vram","packet","overflow","identity","stop","side")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path):
    return [list(map(int,r.split())) for r in path.read_text().splitlines()]


def measures(events):
    assert [r[0] for r in events]==list(range(907,976))
    return dict(intervals=len(events)-1,
                vblanks=sum(round((b[2]-a[2])/BLANK) for a,b in zip(events,events[1:])),
                gap_clocks=events[-1][2]-events[0][2],
                end_ack=events[-1][3],first_start=events[0][1],
                until_ack=events[-1][3]-events[0][1])


def report(work,scan,gate):
    base_dir=ROOT.parent/"probes/nes-board1183/final"
    data={"phases":{},"cache":"acknowledged 905/906 target banks",
          "setup":"1184 board05 unchanged checker; independent capture-port RTL and native 65816 replay",
          "clock_hz":CLOCK,"return_deadline":35102,
          "budget":{"journal_bits":5120,"snes_scatter_wram_bytes":512,
                    "external_history_bytes":8192,"snes_data_and_expected_map_bytes":16384},
          "scope":["Canonical planner images from recorded collector data; not a continuously running game.",
                   "One synchronous memory response cycle, shared port grant on three of every four cycles.",
                   "Original contended tile-ready traces, actual SNES map/tile/palette/OAM transfers.",
                   "Cold recovery re-collects a full archived image. Boot and full-board placement are outside this replay."]}
    data["consumer_rom_sha256"]=hashlib.sha256(image(direct=True,scatter=True)[0]).hexdigest()
    data["collector_planner_pages_sha256"]=digest(ROOT.parent/"probes/nes-share1184/source02/cold.bin")
    data["retained_verifier_sha256"]=digest(ROOT/"src/nes/rtl/nes_map_bus1184.sv")
    for i,lead in enumerate((6,24)):
        name=f"phase{i+1}"
        cs=rows(scan/f"commit{i}.txt")
        assert [r[0] for r in cs]==list(range(907,976))
        assert (scan/f"journal{i}.txt").read_bytes()==(work/"scan04"/f"journal{i}.txt").read_bytes()
        log=scan/f"scan{i}.log"
        assert "PASS1185" in log.read_text(errors="replace")
        phase=data["phases"][name]={"lead_lines":lead,"cases":{},
                    "history_commit_84MHz_ticks":[min(r[1] for r in cs),max(r[1] for r in cs)],
                    "journal_sha256":digest(scan/f"journal{i}.txt"),"producer_log_sha256":digest(log)}
        for mode in MODES:
            case=work/("f-"+mode)/name
            events=rows(case/"events")
            s=measures(events);phase["cases"][mode]=s
            assert all(r[1]<=r[1]+r[6]<=r[1]+r[5]<r[2]<r[9]<r[3] and r[5]<35102 and 225<=r[4]<=246 for r in events)
            recovered=[r[0] for r in events if r[8]]
            expected={"stop":[916,917],"side":[916,917],"vram":[916],"prior":[916],
                      "packet":[910],"overflow":[910],"identity":[910]}.get(mode,[])
            assert recovered==expected
            assert sum(r[1]==3 for r in rows(case/"packets"))==69
            transcript=gate/("f-"+mode+name+".log")
            assert "PASS BOARD TRACE finals=71" in transcript.read_text(errors="replace")
            side=rows(case/"sides.txt")
            ppu=[sum(r[k] for r in side) for k in (2,3,4)]
            assert ppu==[9744,35328 if mode=="palette" else 0,3816]
            s.update(return_range=[min(r[5] for r in events),max(r[5] for r in events)],
                     return_after_last_read_max=max(r[5]-r[6] for r in events),
                     public_line_max=max(r[4] for r in events),cold_recoveries=recovered,
                     ppu_tile_palette_oam_bytes=ppu,events_sha256=digest(case/"events"),
                     bus_sha256=digest(case/"board_bus.txt"),board_rtl_log_sha256=digest(transcript))
            if mode in ("normal","palette"):
                legacy="case-ok" if mode=="palette" else "case-delta"
                base=measures(json.loads((base_dir/legacy/"series.json").read_bytes())[f"control-{lead}"])
                s["original_1180"]=base
                s["ack_gain_ms"]=(base["until_ack"]-s["until_ack"])*1000/CLOCK
                s["last_valid_e0"]=events[-1][9]
                assert s["vblanks"]<base["vblanks"] and s["gap_clocks"]<base["gap_clocks"] and s["ack_gain_ms"]>0
                assert sum(r[7] for r in events)==22218 and sum(r[10] for r in events)==25921
                assert all(r[10]*6==r[7]*7 for r in events)
                if mode=="normal":
                    phase["spi_and_page_dma"]=measures(rows(work/"test01"/name/"events"))
                    phase["direct_and_page_dma"]=measures(rows(work/"direct01"/name/"events"))
                    phase["changed_bytes"]=sum(r[7] for r in events)//6
                    phase["last_commit_complete_upper_bound_after_e0_master_clocks"]=(cs[-1][1]*CLOCK+83999999)//84000000
    return data


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("work","scan","gate","out"):p.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args()
    a.out.write_bytes((json.dumps(report(a.work,a.scan,a.gate),indent=2)+"\n").encode())
