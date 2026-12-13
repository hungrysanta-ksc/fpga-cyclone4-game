# SPDX-License-Identifier: MIT
"""Reconcile the physical build and all clocked CPU cases without assuming a timing pass."""
import argparse
import hashlib
import json
import re
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def measure(directory, rows):
    assert [r[0] for r in rows] == list(range(907, 976))
    assert all(r[1] < r[2] < r[3] and 225 <= r[4] <= 246 for r in rows)
    gaps = [b[2] - a[2] for a, b in zip(rows, rows[1:])]
    source = [list(map(int, r.split())) for r in (directory/"source.txt").read_text().splitlines()]
    wire = [bytes.fromhex(r) for r in (directory/"source_wire.txt").read_text().splitlines()]
    assert len(source) == len(wire)
    data_bytes, last_e0 = [], {}
    for i, (packet, (g, seq, n, start, ready, ack)) in enumerate(zip(wire, source)):
        assert seq == i % 65536 and len(packet) == n+16 and start < ready <= ack
        if packet[0] == 3:
            last_e0[g] = ack + (20*8*21477272 + 2624999)//2625000
        if g >= 907 and n:
            data_bytes.append(n)
    assert all(r[2] < last_e0[r[0]] < r[3] for r in rows)
    side = [list(map(int, s.split())) for s in (directory/"sides.txt").read_text().splitlines()]
    return dict(frames=len(rows), intervals=len(gaps), vblank_sum=sum(round(g/357368) for g in gaps),
                display_gap_clocks=sum(gaps), last_ack=rows[-1][3], last_valid_e0=last_e0[975],
                from_first_public_to_last_ack=rows[-1][3]-rows[0][2], max_public_line=max(r[4] for r in rows),
                return_clocks=[min(r[7] for r in rows), max(r[7] for r in rows)],
                return_on_time=sum(r[7]<35102 for r in rows), full_updates=sum(r[6] for r in rows),
                warm_map_bytes=sum(data_bytes), warm_data_packets=len(data_bytes),
                side_dma_bytes={k:sum(r[i] for r in side) for i,k in enumerate(("tile","palette","oam"),2)},
                event_sha256=digest(directory/"events"), packet_sha256=digest(directory/"source_wire.txt"))


def main(work, board, output):
    prev=json.loads(Path("analysis/nes-board1183.json").read_bytes())["matched"]
    results={}
    for title in ("Normal","Palette","Prior","Vram","Stop","Side"):
        folder=work/("runFinal"+title)
        sets=json.loads((folder/"series.json").read_bytes())
        results[title]={k:measure(folder/k,v) for k,v in sets.items()}
        for lead in (6,24):
            board_case=results[title][f"board-{lead}"]
            # The final bounds checks changed CPU timing. Reuse an RTL run only
            # if both the source packet stream and every bus write/read agree.
            old=work/("run"+title.lower())/f"board-{lead}"
            new=folder/f"board-{lead}"
            for trace in ("board_bus.txt","source_wire.txt"):
                assert digest(old/trace)==digest(new/trace)
            transcript=work/"sim04"/(old.parent.name+old.name+".log")
            assert "PASS BOARD TRACE finals=71" in transcript.read_text(errors="replace")
            board_case["checked_bus_sha256"]=digest(new/"board_bus.txt")
            board_case["rtl_transcript_sha256"]=digest(transcript)
            assert board_case["full_updates"]==(22 if title in ("Normal","Palette") else 23)
            if title in ("Normal","Palette"):
                key=("delta" if title=="Normal" else "ok")+f"-{lead}"
                board_case["archived_1180"]=prev[key]["control"]
    raw=(work/"source02/cold.bin").read_bytes()
    assert len(raw)==71*4096
    pages=[raw[i:i+4096] for i in range(0,len(raw),4096)]
    target=[sum(a!=b for a,b in zip(pages[i],pages[i-2])) for i in range(2,71)]
    spare=[sum(a!=b for a,b in zip(pages[i],pages[i-3])) for i in range(3,71)]
    build=work/board
    output_files=build/"output_files"
    rpt=(output_files/"board.fit.rpt").read_text(errors="replace")
    sta=(output_files/"board.sta.summary").read_text()
    slack={}
    for typ,val in re.findall(r"Type\s+:.*? (Setup|Hold|Recovery|Removal|Minimum Pulse Width).*?\nSlack\s+:\s*([-\d.]+)",sta):
        slack[typ]=min(float(val),slack.get(typ,float("inf")))
    proofs={}
    for name,mark in (("boot","PASS564"),("directed","PASS board"),("transport0","PASS680"),
                      ("transport3.5","PASS680"),("packets","PASS source packets 88")):
        log=work/"sim04"/(name+".log")
        assert mark in log.read_text(errors="replace")
        proofs[name]=digest(log)
    report=dict(rtl_proofs=proofs,selected=board, device="EP4CE15F17C8",tool="Quartus Lite 25.1std seed 1",
                lab=int(re.search(r"Total LABs: +partially or completely used +; ([\d,]+)",rpt)[1].replace(",","")),
                m9k=int(re.search(r"; M9Ks +; (\d+)",rpt)[1]), worst_slack_ns=slack,
                fit_sha256=digest(output_files/"board.fit.rpt"),sta_sha256=digest(output_files/"board.sta.rpt"),
                source_hashes=json.loads((build/"sources1183.json").read_bytes()),
                page_packets_sha256=digest(work/"source02/pages.bin"), cold_source_sha256=digest(work/"source02/cold.bin"),
                collection_deadline_exclusive_clocks=35102, master_hz=21477272,
                external_io_unconstrained={"input_ports_setup_hold":[54,54],"output_ports_setup_hold":[54,55]},
                scope=["Archived collector wire replay through native C planner; ARM execution time excluded.",
                       "Native 65816 verification ROM, modelled 2.625 MHz SPI scheduling, staged board RTL gates tested separately.",
                       "Side transfers use archived shared-ROM grant traces. Production ROM retained for Quartus.",
                       "Full-page recovery uses the previous independent reference image as its comparison oracle."],
                changed_bytes_vs_target_69=[min(target),max(target),sum(target)],
                changed_bytes_vs_reused_staging_68=[min(spare),max(spare),sum(spare)],
                cases=results)
    output.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--work",type=Path,required=True)
    parser.add_argument("--board",required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    main(args.work,args.board,args.out)
