# SPDX-License-Identifier: MIT
"""Compare matched card latency cases. Require safe reveals only on the guarded ROM."""
import csv,hashlib,json,sys
from pathlib import Path
from report_nes_verify1253 import board,read,ROOT,pressure,warm,cold,ms
from replay_nes_pace1254 import previous,optimize
from build_nes_card1255 import protect,verifier,cart,contents

def pins(path):
    d=read(path/"pins.json")
    sample=d["66"]
    assert d["charge"]==sample["total"]-d["stub"]
    for n in (1,256,2048):
        assert d[f"busy{n}"]["total"]==sample["total"]+16*n
    bad=[k for k,v in d.items() if isinstance(v,dict) and v["status"]]
    assert set(bad)=={"crc","status","wrong","data","lane0","lane1","lane2","lane3"}
    return dict(insns=sample["total"],crc_entry=sample["crc_entry"],after_crc_entry=sample["total"]-sample["crc_entry"],
                charge=d["charge"],bad=bad)

def check_pages(d,sha,safe=True):
    assert hashlib.sha256((d/"test.sfc").read_bytes()).hexdigest()==sha
    shows=[]
    for g in ("970","972"):
        p=d/g
        after=(p/"after.bin").read_bytes()
        assert len(after)==81920
        assert (p/"receipts.bin").read_bytes()==(ROOT/f"fat02/fast/{g}/receipts.bin").read_bytes()
        for bank in (0,1):
            data=(p/f"map-{2-bank}.bin").read_bytes()
            assert len(data)==4096
            for at in (bank*4096,8192+bank*4096,49152+bank*16384):
                assert data==after[at:at+4096]
        with (p/"window.csv").open() as f:rows=list(csv.DictReader(f))
        shows.extend(int(r["line"]) for r in rows if r["event"]=="reveal")
    result=cold(d,None if safe else shows)
    return shows,result["resume_ms"]

def measure(d,sha,safe):
    lines,resume=check_pages(d,sha,safe)
    st=[int((d/g/"overlap.txt").read_text().split()[0]) for g in ("970","972")]
    reads=[list(map(int,line.split())) for line in (d/"read.log").read_text().splitlines()]
    assert [r[0] for r in reads]==[1,2]
    due=[int((d/g/"overlap.txt").read_text().split()[2]) for g in ("970","972")]
    assert all(t>=ready for (_,_,t),ready in zip(reads,due))
    with (d/"972/window.csv").open() as f:
        ack=[int(r["clock"]) for r in csv.DictReader(f) if r["event"]=="ack"][-1]
    return dict(lines=lines,first_empty=reads[0][1]-1,first_payload_ms=ms(reads[0][2]-st[0]),
                retry_payload_ms=ms(reads[1][2]-st[1]),retry_to_resume_ms=resume,first_to_ack973_ms=ms(ack-st[0]))

def phase(root,lead,sha,old):
    direct=warm(lead,root/"final")
    enter=(root/f"final/keys01/switch-{lead}.log").read_text().splitlines()[-1]
    pc,t=map(int,enter.split())
    assert pc==0xa000 and t<0
    direct["handoff_before_origin"]=-t
    cases={}
    for delay in (0,1000):
        key=f"{delay}-{lead}"
        a=measure(root/"base/cpu"/key,old,False)
        b=measure(root/"fast/cpu"/key,old,False)
        c=measure(root/"fast/cpu02"/key,sha,True)
        assert c["first_empty"]<a["first_empty"] and c["first_to_ack973_ms"]<a["first_to_ack973_ms"]
        assert c["first_payload_ms"]<a["first_payload_ms"] and c["retry_payload_ms"]<a["retry_payload_ms"]
        cases[delay]=dict(baseline=a,crc_only=b,guarded=c)
        print(lead,delay,c)
    fault=root/f"fault-{lead}"
    injected=[line.split() for line in (fault/"init.log").read_text().splitlines()]
    for n,where in (("1",0x2000),("2",0x3ab3)):
        events=[(k,int(v)) for i,_,k,v in injected if i==n]
        assert events.index(("damage",where))<events.index(("8000",0))<events.index(("first",0))
    return dict(input1252=pressure(lead,ROOT),direct=direct,delay_us=cases,damage=check_pages(fault,sha))

def report(root):
    flash=read(root/"link01/link.json")["candidate"]
    assert flash["free"]>=0 and (root/"link-pins.json").read_bytes()==(ROOT/"link-pins.json").read_bytes()
    hardware=board(root/"fit01",lambda b:protect(optimize(previous(b))),verifier)
    old=hashlib.sha256(cart(contents(root.parent/"nes-window1254/fit01/inputs"))).hexdigest()
    stats={key:pins(root/key) for key in ("base","fast")}
    assert stats["fast"]["insns"]<stats["base"]["insns"]
    for key in stats:
        for delay in (0,1000):
            io=read(root/key/f"sd{delay}/arm.json")
            assert io["receipts"]==198 and io["mail"]==["7a00ff","7a07f801fe"] and io["menu_crc32"]=="0xc014b571"
            assert io["sector_calls"]=={"0":778,"50":10,"100":32,"149":10,"199":264}
            assert not io["warning"] and io["pin_insns"]==stats[key]["charge"] and io["delay_us"]==delay
    stops=read(root/"idle-stop.json")
    assert set(stops)=={"6","24"} and all(len(a)==2 and all(0<s["latched"]<s["halted"]<4096 for s in a) for a in stops.values())
    guards=read(root/"guards.json")
    assert [s["restarted"] for s in guards["stops"]]==[True,True,False]
    assert len(guards["expiry"])==5 and not any(s["new_packets"] for s in guards["expiry"].values())
    direct=read(root/"first02/cost.json")
    assert direct["counts"]=={"0":778,"48":14,"97":29,"145":14,"195":264} and direct["mail"]==io["mail"]
    pages=read(root/"vectors.json")
    assert pages["basis"]==80 and len(pages["pages"])==12
    phases={lead:phase(root,lead,hardware["sha256"],old) for lead in (6,24)}
    output=dict(scope="Linked ARM/FatFs with scripted CMD17. Charge sampled pin routine minus stub at 3 cycles/instruction, 84 MHz. Mesen replay, 1252 input traces. Direct origin field 86. No physical card, console or BASE scanout.",
        flash=flash,board=hardware,driver=stats,vectors=pages,menu_crc32=io["menu_crc32"],mail=io["mail"],
        cmd17=io["sector_calls"],guards=guards,idle_stop=stops,phases=phases)
    Path("analysis/nes-window1255.json").write_bytes((json.dumps(output,indent=2)+"\n").encode())

if __name__=="__main__":report(Path(sys.argv[1]))
