# SPDX-License-Identifier: MIT
"""Join actual SPI/RTL, 65816 replay and full-fit evidence without conflating clocks."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
from build_nes_cart1186 import list_routine
from receiver_nes1185 import image
from report_nes_lease1185 import CLOCK,measures,rows


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def report(work):
    root=Path(__file__).resolve().parents[1]
    base=json.loads((root/"analysis/nes-lease1185.json").read_text())
    assert hashlib.sha256(image(True,True)[0]).hexdigest()==base["consumer_rom_sha256"]
    fit=work/"fit06"
    name="board.fit.rpt"
    rpt=(fit/"output_files"/name).read_text(errors="replace")
    m9k=re.search(r"; M9Ks\s+; ([\d,]+) / ([\d,]+)",rpt)
    summary=(fit/"output_files/board.fit.summary").read_text()
    le=re.search(r"Total logic elements : ([\d,]+) / ([\d,]+)",summary)
    assert "Fitter Status : Failed" in summary and "Error (170048)" in (fit/"compile.log").read_text(errors="replace")
    assert not (fit/"output_files/board.sta.rpt").exists()
    sim=work/"sim04"
    assert "PASS1186 all 71" in (sim/"pages.log").read_text()
    assert (sim/"journal.txt").read_bytes()==(work/"sim03/journal.txt").read_bytes()
    hashes={str(p.relative_to(work)):digest(p) for p in [
        fit/"compile.log",fit/"output_files"/name,fit/"output_files/board.fit.summary",sim/"pages.log",
        sim/"journal.txt",*(fit/"inputs"/s for s in ("nes_cart_delta1186.sv","nes_capture_delta1185.sv",
        "nes_sink_bus165.sv","nes_sink_bridge165.sv","nes_sink_spi165.sv","list1186.hex","sink-program.hex"))]}
    out=dict(fit=dict(logic=[int(x.replace(",","")) for x in le.groups()],
                      m9k=list(map(int,m9k.groups())),routed_sta=False),
             spi_hz=2625000,wire_bytes=32*(16+128+3),wram_list_bytes=512,
             list_code_bytes=len(list_routine()),capture_ram_bytes=4096,history_ram_bytes=8192,
             journal_bits=2*128*20,phases={},sha256=hashes)
    for i,skew in enumerate(("0","3.5"),1):
        ph=f"phase{i}"
        phase=out["phases"][ph]={}
        log=sim/f"phase{skew}.log";hashes[str(log.relative_to(work))]=digest(log)
        msg=log.read_text()
        assert "PASS1186 SPI window cold STOP history" in msg
        frames=[list(map(int,v)) for v in re.findall(r"FRAME1186 (\d+) (\d+) (\d+) (\d+)",msg)]
        assert [r[:2] for r in frames]==[[905,1],[906,1],[907,0],[908,1],[909,1],[910,0]]
        phase["spi_through_release_84MHz"]=frames
        for mode in ("ok","stopside"):
            e=work/("cpu02-"+mode)/ph/"events"
            hashes[str(e.relative_to(work))]=digest(e)
            ev=rows(e);values=measures(ev)
            assert all(x[1]<x[1]+x[5]<x[2]<x[9]<x[3] and 225<=x[4]<=246 for x in ev)
            rec=[x[0] for x in ev if x[8]]
            assert rec==([] if mode=="ok" else [916,917])
            side=rows(e.with_name("sides.txt"))
            values.update(full=rec,max_line=max(x[4] for x in ev),
                          release_range=[min(x[5] for x in ev),max(x[5] for x in ev)],
                          returned_before_deadline=sum(x[5]<=35102 for x in ev),
                          tile_palette_oam_bytes=[sum(x[j] for x in side) for j in [2,3,4]])
            if mode=="ok":
                ref=base["phases"][ph]["cases"]["normal"]
                values["vblanks_1185"]=ref["vblanks"]
                values["vblanks_1180"]=ref["original_1180"]["vblanks"]
                values["ack_later_than_1180_ms"]=(values["until_ack"]-ref["original_1180"]["until_ack"])*1000/CLOCK
            phase[mode]=values
    raw=(work.parent/"nes-share1184/source02/pages.bin").read_bytes()
    pos=0;sizes=[]
    while pos<len(raw):
        runs,=struct.unpack_from("<H",raw,pos);pos+=2;nbytes=0
        for _ in range(runs):
            _,n=struct.unpack_from("<HH",raw,pos);pos+=4+n;nbytes+=19+n
        sizes.append(nbytes)
    assert pos==len(raw) and len(sizes)==71
    out["existing_dirty_runs_warm_wire_bytes"]=[min(sizes[2:]),max(sizes[2:])]
    lines=iter((sim/"journal.txt").read_text().splitlines())
    counts=[]
    for line in lines:
        g,_,_,n=map(int,line.split())
        assert g==907+len(counts)
        counts.append(n)
        for _ in range(n): next(lines)
    assert sum(counts)==3703 and len(counts)==69
    # Optimistic bounds, excluding planner, arbitration and inter-transaction idle.
    out["sparse_wire_sensitivity"]={}
    for entry in (3,6):
        per_packet=240//entry
        clocks=[(entry*n+19*((n+per_packet-1)//per_packet))*8*CLOCK/2625000+
                8196*CLOCK/84000000 for n in counts]
        out["sparse_wire_sensitivity"][str(entry)]=dict(
            entry_bytes=entry,range_master_clocks=[min(clocks),max(clocks)],
            exceed_35102=sum(c>35102 for c in clocks))
    out["scope"]=["The board collector stores NES CHR identities; the canonical SNES slot map is formed by the ARM planner.",
                  "This candidate stages a canonical map from that planner format via physical E1 into separate board RAM. The original geometry lease remains separate.",
                  "First-transfer to reusable page includes the test SPI transaction spacing. CPU replay charges 1233836 host ticks; live planner, IRQ and additional concurrent SPI work are excluded.",
                  "69 public frames, 68 intervals, from identical warm banks. Replays execute the bank-41 list routine with real SNES WRAM and PPU DMA. Physical console timing is unavailable."]
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("work",type=Path);p.add_argument("out",type=Path)
    args=p.parse_args();args.out.write_text(json.dumps(report(args.work),indent=2)+"\n",encoding="utf-8")
