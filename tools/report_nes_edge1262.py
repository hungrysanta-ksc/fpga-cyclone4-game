# SPDX-License-Identifier: MIT
"""Check the final ROM, matched E1 boundaries, actual DMA and ACK clocks."""
import csv,json,sys
from pathlib import Path
from report_nes_status1261 import (PREV,ROOT,fit_report,read,cart,contents,digest,controls,spans,
    verify_tiles,timeline,beam_gate,inspect,check_pages,warm,pressure,bus)
from report_nes_tile1257 import verify_payload
from replay_nes_edge1262 import REF,SITES
from build_nes_edge1262 import optimize,poll,decode,receiver,idle_code

def board(out):
    def tree(p):
        return {f.relative_to(p).as_posix():f.read_bytes() for f in p.rglob("*") if f.is_file()}
    current=tree(out/"inputs")
    origin=REF/"fit01/inputs"
    ref=tree(origin)
    assert current.keys()==ref.keys()
    assert {n for n in current if current[n]!=ref[n]}=={"sink-program.hex"}
    old=cart(contents(origin))
    image=cart(contents(out/"inputs"))
    assert digest(old)==read(Path("analysis/nes-window1261.json"))["board"]["sha256"]
    assert image==optimize(old) and decode(image)==receiver(decode(old))
    assert decode(image)[0xddf:0xde3].hex()=="c9ecb010"
    result=fit_report(out,current,old,image,len(idle_code()))
    result["poll"]=digest(poll(old))
    return result

def sample(d,sha):
    data=controls(d,spans(d,sha))
    beam_gate(d,data)
    start,_,due=map(int,(d/"970/overlap.txt").read_text().split())
    data["ready"]=due-start
    rows=[(int(t)-due,k) for i,t,k,v in inspect(d) if i=="1" and k in ("poll","joint","first")]
    seen=0
    for t,k in rows:
        if k=="poll":seen=0
        if k=="joint":
            seen+=1
            if -1963<=t<0:
                data.update(first_busy_read=seen,busy_before_ready=-t)
                break
    assert rows[-1][1]=="first" and rows[-1][0]==data["reads"]["accepted_to_first_clocks"]
    # Report elapsed clocks, removing each run's own initial STOP entry.
    gen=timeline(d)
    data["ack973"]=gen[-1]["ack"]-start
    for page in ("970","972"):
        with (d/page/"window.csv").open() as f:
            trace=[r for r in csv.DictReader(f) if r["g"]=="2"]
        def stamp(key):
            [r]=[r for r in trace if r["event"]==key]
            return int(r["clock"])
        if page=="970":
            data["dma971"]=[[int(r["frame"]),int(r["line"]),int(r["value"])] for r in trace
                            if r["event"]=="ppu_dma" and int(r["value"])>64]
            data["upload971"]=stamp("upload165_entry")-start
        else:
            data["final_to_upload"]=stamp("final_upload212_same_blank212")-stamp("final212")
            data["reveal_to_ack"]=gen[-1]["ack"]-stamp("reveal")
    return data

def compare(root,lead,delay,hw):
    key=f"{delay}-{lead}"
    normal=delay in (0,1000)
    ref=(REF/"edge" if normal else root.parent/"old")/key
    trial=root/("edge" if normal else "seam")/key
    old=sample(ref,hw["old"])
    new=sample(trial,hw["sha256"])
    assert new["ready"]==old["ready"] and new["ack973"]<old["ack973"]
    assert all(b<=a for a,b in zip(old["fields"],new["fields"]))
    for name in ("max_probe_gap","all_control","empty_ready_samples"):
        assert new["reads"][name]<old["reads"][name]
    for page in ("970","972"):
        actual=trial/page
        # The late short-tile route bypasses the $2f24 descriptor hook.
        # Require a cycle-identical rerun with every $420b write audited.
        if delay==1000:
            actual=root/"ports"/key/page
            # Untouched WRAM and VRAM contain random power-up bytes.
            # Check the written map and tile ranges against the payload on both runs.
            if page=="970":assert check_pages(actual.parent,hw["sha256"])==check_pages(trial,hw["sha256"])
            verify_payload(trial/page,ref/page,672 if page=="970" else 448)
            for f in ("window.csv","receipts.bin","arrivals.tsv","seal528.csv"):
                assert (actual/f).read_bytes()==(trial/page/f).read_bytes()
        new["tiles"+page]=verify_tiles(actual,ref/page,672 if page=="970" else 448,ports=delay==1000)
    if delay=="last":
        assert old["first_busy_read"]==32
        assert new["reads"]["accepted_to_first_clocks"]<old["reads"]["accepted_to_first_clocks"]
    if delay==("own" if lead==6 else "offset"):assert new["first_busy_read"]==32
    if normal:
        mid=sample(root.parent/"poll"/key,hw["poll"])
        assert mid["ready"]==new["ready"] and new["final_to_upload"]<mid["final_to_upload"]
        if delay==0:
            assert new["fields"]==[70,78,93,101] and old["fields"]==[70,79,94,102]
            assert [78,225,640] in old["dma971"] and [77,250,640] in new["dma971"]
        else:assert old["fields"]==new["fields"]==[117,126,142,151]
    print(lead,delay,old["reads"]["accepted_to_first_clocks"],new["reads"]["accepted_to_first_clocks"],
          new["fields"],new["ack973"]-old["ack973"],flush=True)
    if not normal:
        def detail(x):
            return dict(sample=x.get("first_busy_read"),ready=x["ready"],first=x["reads"]["accepted_to_first_clocks"],
                        fields=x["fields"],lines=x["lines"],ack973=x["ack973"])
        return dict(before=detail(old),after=detail(new))
    return dict(before=old,split_counters=mid,after=new)

def phase(root,lead,hw):
    cases={delay:compare(root,lead,delay,hw) for delay in (0,1000)}
    tests=["last","own"]+([] if lead==6 else ["offset"])
    seam={name:compare(root,lead,name,hw) for name in tests}
    damage={}
    for mode,sites in SITES.items():
        d=root/f"edge/{mode}-{lead}"
        rows=inspect(d)
        for n,where in enumerate(sites,1):
            events=[(k,int(v)) for i,_,k,v in rows if int(i)==n]
            assert events.index(("damage",where))<events.index(("8000",0))<events.index(("first",0))
        damage[mode]=dict(offsets=sites,recovery=check_pages(d,hw["sha256"]))
    stop=read(root/f"stop-{lead}.json")
    assert all(0<stop[str(n)]<4096 for n in (0,1,7,8))
    assert len(stop["idle"])==2 and all(0<x["latched"]<x["halted"]<4096 for x in stop["idle"]+[stop["busy"]])
    direct=warm(lead,root/"final")
    ref=warm(lead,REF/"final")
    assert direct["intervals"]==68 and direct["max_line"]<=246 and direct["last_ack"]==ref["last_ack"]
    pc,t=map(int,(root/f"final/keys01/switch-{lead}.log").read_text().splitlines()[-1].split())
    assert pc==0xa000 and t<0
    direct.update(first_delta_1261=direct["first_ack"]-ref["first_ack"],handoff_before_origin=-t)
    inputs=pressure(lead,ROOT)
    assert inputs["release"]<=35102
    return dict(boundary=seam,input1252=inputs,direct=direct,delay_us=cases,stop=stop,damage=damage)

def report(root):
    hw=board(root/"fit01")
    print(hw,flush=True)
    arm=read(Path("analysis/nes-window1258.json"))
    assert digest((PREV/"link01/candidate/firmware.stm").read_bytes())==arm["flash"]["sha"]
    assert (PREV/"link-pins.json").read_bytes()==(ROOT/"link-pins.json").read_bytes()
    for delay in (0,1000):
        io=read(PREV/f"fast/sd{delay}/arm.json")
        assert io["receipts"]==198 and not io["warning"]
        assert io["mail"]==arm["mail"]==["7a00ff","7a07f801fe"]
        assert io["menu_crc32"]==arm["menu_crc32"]=="0xc014b571"
    result=dict(scope="Mesen receiver with fixed 1258 ARM timing and nominal E1 lead. Separate Questa SPI. Reused input trace and menu command. No physical SD, BASE scanout or FPS.",
                board=hw,bus=bus(root/"bus01"),mail=arm["mail"],menu_crc32=arm["menu_crc32"],
                phases={lead:phase(root,lead,hw) for lead in (6,24)})
    Path("analysis/nes-window1262.json").write_bytes((json.dumps(result,indent=2)+"\n").encode())

if __name__=="__main__":report(Path(sys.argv[1]))
