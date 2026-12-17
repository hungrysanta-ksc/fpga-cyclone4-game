# SPDX-License-Identifier: MIT
"""Check a real exporter run against 1208, keeping the measured OBJ issue times."""
import argparse
import json
import re
from pathlib import Path
from replay_nes_window1207 import load, BASE, P
from report_nes_lease1185 import digest
from test_nes_stream1206 import collect


def prepare(folder,out):
    log=(folder/"capture.log").read_text()
    assert "PASS1207 capture" in log and "PASS1209 shared" in log
    exp=[list(map(int,x)) for x in re.findall(r"EX1209 (\d+) (\d+) (-?\d+) (\d+) (\d+)",log)]
    obj=[list(map(int,x)) for x in re.findall(r"OBJ1209 (\d+) (\d+) (-?\d+) (\d+)",log)]
    src=load(folder/"collected.txt")
    ref=load(P/"nes-window1208/bus02/collected.txt")
    old=load(BASE/"capture03/stream.txt")
    assert [r[0] for r in exp]==[r[0] for r in obj]==list(range(905,976))
    timing=[]
    out.mkdir()
    with (out/"stream.txt").open("w") as fp:
        for (g,reads,first,clashes,request),(gg,n,last,free) in zip(exp,obj):
            row=src[g]
            (raw,seal,returned,done,ready),=row["E"]
            previous=ref[g]
            assert gg==g and free==returned and n==8*len(row["O"])
            assert free==max(request,last+2 if n else seal+1) and free-seal<=35102
            assert row["M"]==previous["M"] and row["W"]==previous["W"]
            assert [raw,seal]==previous["E"][0][:2]
            assert done-previous["E"][0][3]==clashes and clashes<=reads
            assert len(row["O"])==len(previous["O"])
            for a,b in zip(row["O"],previous["O"]):
                assert a[1:]==b[1:] and 0<=a[0]-b[0]<=clashes
            if g>=907:
                assert ready-previous["E"][0][4]==clashes
            timing.append([g,reads,first-seal if reads else None,clashes,
                           last-seal if n else None,request-seal,free-seal])
            print("B",g,file=fp)
            for k in "MO":
                for event in row[k]:
                    print(k,*event,file=fp)
            # BG FIFO activity precedes OBJ reads and matches the reference.
            print("E",raw,seal,done,old[g]["E"][0][-1],file=fp)
    collect(out)
    result=dict(columns=["generation","query2_count","first_query_after_seal","stalls",
                         "last_slot_read","return_request","physical_return"],timing=timing,
                scope="native_export203, tx_ready=1, immediate prepared ACK",
                collected_sha256=digest(folder/"collected.txt"),
                reads=sum(x[1] for x in timing),conflicts=sum(x[3] for x in timing),
                delayed_frames=sum(x[3]>0 for x in timing),max_stalls=max(x[3] for x in timing),
                delayed_returns=sum(x[6]>x[5] for x in timing),peak_release=max(x[6] for x in timing))
    print({k:v for k,v in result.items() if type(v)==int})
    (out/"observed.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("out",type=Path)
    a=p.parse_args()
    prepare(a.folder,a.out)
