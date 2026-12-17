# SPDX-License-Identifier: MIT
"""Verify the 1213 FIFO representation, SPI equivalence and display timing."""
import json
import re
import sys
from pathlib import Path
from build_nes_compact1213 import direct_raw,literal_only
from report_nes_borrow1212 import ROOT,report,digest


def arm_check(log):
    """Replay actual D1 payloads through the deferred-BEGIN ARM receivers."""
    from test_nes_input1195 import CONTROL,CANDIDATE,Receiver,layout,reset,field
    sets=[]
    for start,n,hexdata in re.findall(r"DUMP1213 (\d+) (\d+) ([0-9a-fA-F]+)",log):
        start,n=int(start),int(n)
        b=bytes.fromhex(hexdata)
        if start==0:
            assert b[:2]==b"\xe0\x00" and b[4:12]==bytes.fromhex("2237000000000000")
            sets.append([])
        h=b[12:] if not start else b
        assert h[:2]==b"\xff\xff" and int.from_bytes(h[4:6],"big")==start
        assert int.from_bytes(h[6:8],"big")==n
        sets[-1].append((b,n))
    lengths=[1,2,3,4,79,80,81,164,165,1056,1056,87]
    assert [sum(n for b,n in seq) for seq in sets]==lengths
    def begin(cpu,blocks):
        reset(cpu)
        cpu.token=65530
        cpu.index=0
        cpu.prepared=cpu.retired=False
        cpu.blocks=blocks+[b""]
    results={}
    for version,image in ((1194,CONTROL),(1195,CANDIDATE)):
        cpu=Receiver(image)
        offsets=layout(image)[1]
        accepted=overflow=0
        for i,seq in enumerate(sets):
            begin(cpu,[b for b,n in seq])
            at=0
            for b,n in seq:
                ok=cpu.poll()
                if version==1195 and i==10 and at+n>512:
                    assert not ok and field(cpu,offsets,"error","B")== (34,)
                    assert not any(e["op"] in ("D2","D3") for e in cpu.events)
                    overflow+=1
                    break
                assert ok and [e["op"] for e in cpu.events].count("D2")==1,(version,i,at,cpu.events)
                accepted+=1
                at+=n
                values=field(cpu,offsets,"maps","H"*at)
                if version==1195:
                    tags=field(cpu,offsets,"physical","H"*field(cpu,offsets,"ntiles","H")[0])
                    values=[tags[v&511] | (v&0xc000) for v in values]
                expected=[0x2546 if i in (8,9) else (0x2300 if i==11 else 0x2100)+j for j in range(at)]
                assert list(values)==expected,(version,i,at)
        # Keep D1 transport CRC correct but spoil a map payload after
        # computing its inner CRC. No bad map may be popped.
        b=sets[4][0][0]
        for index in (14,17,21,len(b)-1):
            broken=bytearray(b)
            broken[index]^=1
            begin(cpu,[bytes(broken)])
            assert not cpu.poll() and cpu.index==0
            assert not any(e["op"] in ("D2","D3") for e in cpu.events)
        results[str(version)]=dict(elf_sha256=digest(image),accepted=accepted,
                                   slot_overflow_rejected=overflow,corrupt_rejected=4)
    return results


def check_equivalence(log,runs,spi):
    for mode,label in enumerate(("raw","compressed")):
        subset=[r for r in runs if r[2]==mode]
        clocks=[r[-1] for r in subset]
        assert max(clocks)<=0 and max(r[0]+r[1] for r in subset)==1056
        if mode==0:
            assert {1,2,3,4,79,80,84}<={r[1] for r in subset}
        spi[label]=dict(blocks=len(subset),payload_bytes=sum(r[3] for r in subset),
                        ready_delta_1212_host_clocks=[min(clocks),max(clocks)])
    assert len(runs)<spi["blocks"] and "PASS1213 modes" in log


def measure(root,wire,cpu,rtl,literal=False):
    before=json.loads((ROOT/"analysis/nes-window1212.json").read_text())
    fit=root/("fit03" if literal else "fit02")
    sim=root/"capture-inputs"
    cap=root/"cap01"
    result=report(fit,sim if sim.exists() else fit,cap,wire,root/"timed01",cpu,rtl,literal_only if literal else direct_raw,1213)
    for name in ("nes_native_export203.sv","nes_geometry_sender653.sv"):
        result["sources"][name]=digest(fit/"inputs"/name)
    traffic=result["traffic"]
    caplog=(cap/"capture.log").read_text()
    cells,other=map(int,re.search(r"PASS1213 exporter (\d+) map (\d+) other",caplog).groups())
    assert cells+other==traffic["records"] and 3*cells+12*other==traffic["queue_bytes_each_way"]
    assert traffic["collected_sha256"]==before["traffic"]["collected_sha256"]
    assert traffic["peak_release"]<=35102 and "** Fatal:" not in caplog
    traffic.update(map_cells=cells,ordinary_records=other,identical_capture_1212=True)
    spi=result["spi"]
    log=(wire/"wire.log").read_text()
    runs=[tuple(map(int,r)) for r in re.findall(r"CELL1213\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(-?\d+)",log)]
    if literal:
        assert len(runs)==41 and all(r[2]==1 and r[4]==0 for r in runs)
        assert len(runs)<spi["blocks"] and "PASS1213 modes" in log
        spi["map_blocks"]=len(runs)
        spi["map_payload_bytes"]=sum(r[3] for r in runs)
        spi["linked_receiver"]=arm_check(log)
        spi["comparison"]="1212 forced literal for unmatched runs. Separate wire01 uses unmodified 1212."
    else:
        check_equivalence(log,runs,spi)
    result["guards"]+=["paired 1212 exporter and compact queue sequence",
                       "D1 payload and CRC for 1..4,79..81,164,165,1056 cells",
                       "ABORT with partial map"]
    for lead,v in result["phases"].items():
        v["ack_delta_1212"]=v["final_ack"]-before["phases"][str(lead)]["final_ack"]
        assert v["frames"]==69 and v["ack_delta_1212"]==0
    area=result["area"]
    ref=before["area"]["board"]
    current=area["board"]
    assert current["m9k"]==56
    area["change_vs_1212"]={k:current[k]-ref[k] for k in area.pop("change_vs_1211")}
    for module,v in current["inclusive_entities"].items():
        area["entity_changes"][module]={k:x-ref["inclusive_entities"][module][k] for k,x in v.items()}
    return result


if __name__=="__main__":
    root,wire,cpu,rtl,out=map(Path,sys.argv[1:])
    control=measure(root,root/"wire01",cpu,rtl)
    data=measure(root,root/wire,cpu,rtl,True)
    assert data["traffic"]==control["traffic"] and data["phases"]==control["phases"]
    assert data["spi"]["blocks"]==control["spi"]["blocks"]
    data["direct_raw_control"]={k:control[k] for k in ("area","spi","sources")}
    data["scope"]=data["scope"].replace("No live ARM", "Linked ARM replay of separate D1 fixtures. No live ARM")
    out.write_bytes((json.dumps(data,indent=2)+"\n").encode())
    print(data["area"]["change_vs_1212"],data["spi"])
    for lead,v in data["phases"].items():
        print(lead,v["intervals"],v["latest_display_line"],v["final_ack"],v["ack_delta_1212"])
