# SPDX-License-Identifier: MIT
"""Verify the same-session abort and the two full reseeds against cold boot."""
import csv
import json
from pathlib import Path
import sys

from report_nes_oam1242 import (P, ROOT as PREV, board, cpu_check, digest, load,
                                load_pages, rows, scene, screen)
from replay_nes_recover1243 import OLD, PACKETS, LEGACY

ROOT=P/"nes-window1243"
TEST=ROOT/"test08"
CLEAN=TEST/"clean-6"
REF=TEST/"stop-6"


def recover(path,mode):
    result=json.loads((path/"result.json").read_text())
    with (path/"window.csv").open() as f:
        trace=list(csv.DictReader(f))
    assert digest(path/"arrivals.tsv")==digest(CLEAN/"arrivals.tsv")
    record={}
    if mode!="clean":
        assert digest(path/"test.sfc")==digest(REF/"test.sfc")
        events=rows(path/"events")
        assert [e[0] for e in events]==[907,908]
        seq=[line.split() for line in (path/"switch.log").read_text().splitlines()]
        order="abort blank hdma_off stop stop released busy busy empty "
        order+="again blocked" if mode=="reblock" else "released entry"
        assert [e[0] for e in seq]==order.split() and all(e[1]=="909" for e in seq)
        times=[int(e[2]) for e in seq]
        assert all(a<b for a,b in zip([events[-1][7]]+times,times))
        access=[e for e in rows(path/"access") if e[0]==909]
        assert access[-1][1:]==[times[0],2,0x606b,1]
        assert not any(op==2 and (a==0x6062 or 0x6070<=a<=0x6073) for _,_,op,a,_ in access)
        sent=bytes(int(s.split()[3]) for s in (path/"list.log").read_text().splitlines()
                   if s.startswith("909 O "))
        if mode in ("stop","reblock"):
            good=(path/"colors636-909.bin").read_bytes()[512:544]
            assert len(sent)==32 and sent[:1]==good[:1] and sent[1:]==bytes(x^255 for x in good[1:])
            assert any(e[2:]==[1,0x606c,0] for e in access)
            record["dirty_oam_bytes"]=31
        else:
            assert not sent
        record.update(abort=times[0],handshake=times[-1]-times[0])
        if mode=="reblock":
            assert result=={"blocked":True} and not trace and not list(path.glob("*.rgb"))
            return dict(record,blocked=True)
        record["entry_to_poll"]=result["first_packet_poll_masterclock"]-times[-1]
        assert record["entry_to_poll"]>0
    assert result["passed"] and result["last_status"]==1 and result["commits"]==3
    assert result["vram_DMA_B"]==18016
    ack=[e for e in trace if e["event"]=="ack"]
    assert len(ack)==98 and all(int(e["value"]) in (0,1) for e in ack)
    assert [int(e["index"]) for e in ack if e["value"]=="1"]==[40,80,98]
    assert [x["generation"] for x in result["frames"]]==[909,910,911]
    displays=[]
    for f in result["frames"]:
        g=f["generation"]
        data=[e for e in trace if int(e["g"])==g]
        reveal,=[e for e in data if e["event"]=="reveal"]
        end=data[-1]
        assert end["event"]=="ack" and end["op"]=="3" and end["value"]=="1"
        assert int(end["clock"])==f["ACK_masterclock"]>int(reveal["clock"])>f["final_ready_masterclock"]
        assert 225<=int(reveal["line"])<=246
        rgb=path/f"frame-{g}.rgb"
        assert rgb.stat().st_size==256*239*3 and digest(rgb)==digest(CLEAN/rgb.name)
        displays.append([g,int(reveal["line"]),int(reveal["clock"]),int(end["clock"])])
    if "abort" in record:
        record["abort_to_reveal"]=displays[0][2]-record["abort"]
    return dict(record,reveal_and_ack=displays,trace=digest(path/"window.csv"))


def stale(lead):
    bad=ROOT/"negative02"/f"stale-{lead}"
    good=TEST/f"stop-{lead}"
    assert digest(bad/"test.sfc")==digest(good/"test.sfc")
    assert (bad/"switch.log").read_bytes()==(good/"switch.log").read_bytes()
    lines=(good/"arrivals.tsv").read_text().splitlines()
    assert lines[87].startswith("0904") and lines[87][256:264]=="01000000"
    lines[87]=lines[87][:256]+"05000000"+lines[87][264:]
    assert lines==(bad/"arrivals.tsv").read_text().splitlines()
    result=json.loads((bad/"result.json").read_text())
    assert result["frames"]==json.loads((good/"result.json").read_text())["frames"][:2]
    assert result["commits"]==2 and result["last_status"]==224
    with (bad/"window.csv").open() as f:
        trace=list(csv.DictReader(f))
    assert [trace[-1][k] for k in ("g","op","section","event","value")]==["911","9","4","ack","224"]
    assert not (bad/"frame-911.rgb").exists()
    return dict(accepted=[909,910],rejected=911,status=224,trace=digest(bad/"window.csv"))


def report():
    assert digest(CLEAN/"test.sfc")==digest(LEGACY/"client.sfc")==OLD
    rgb=[digest(CLEAN/f"frame-{g}.rgb") for g in (909,910,911)]
    assert len(set(rgb))==3
    recovery={"clean":recover(CLEAN,"clean")}
    for mode in ("stop","limit","mirror","map","reblock"):
        for lead in (6,24):
            key=f"{mode}-{lead}"
            recovery[key]=recover(TEST/key,mode)
    pages,oracle,h=load_pages(P)
    assert pages==oracle
    _,_,side=scene(P,oracle,h)
    cap=load(P/"nes-window1220/cap01/collected.txt")
    normal={}
    for mode,folder,ref in (("normal","cpu01","cpu03"),("retry","retry01","retry01")):
        for lead in (6,24):
            key=f"s1-p{lead}-c1"
            for name in ("access","events","dma-events","oam-port","queue.log","list.log"):
                assert digest(ROOT/folder/key/name)==digest(PREV/ref/key/name), (folder,key,name)
            normal[f"{mode}_{lead}"],_=cpu_check(ROOT/folder,lead,mode,side,cap)
    return dict(legacy=OLD,linked=digest(REF/"test.sfc"),source=digest(PACKETS),
                packets=digest(REF/"arrivals.tsv"),rgb=rgb,recovery=recovery,
                stale={lead:stale(lead) for lead in (6,24)},
                cpu=normal,nominal=screen({k:v["sample"] for k,v in normal.items()}),
                unchanged_1242_area=board(),package_ready=False,
                scope="Mesen CPU and PPU. Warm fault fixtures at lines 114/96, synthetic STOP/release and packet timing. Recovery uses two full E1 frames and one delta. No production ARM, board handoff, or measured hardware FPS.")


if __name__=="__main__":
    Path(sys.argv[1]).write_bytes((json.dumps(report(),indent=2)+"\n").encode())
