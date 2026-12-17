# SPDX-License-Identifier: MIT
"""Compare identical 1258 arrivals on the 1260 and 1261 receivers."""
import csv,json,re,sys
from pathlib import Path
from collections import Counter
from report_nes_wait1260 import (ROOT,PREV,read,pressure,warm,cart,contents,spans,
                                 inspect,check_pages,digest,timeline,verify_tiles)
from replay_nes_status1261 import REF,SITES
from build_nes_wait1260 import decode
from build_nes_status1261 import optimize,patch,EDITS,idle_code

def board(out):
    def tree(p):
        return {f.relative_to(p).as_posix():f.read_bytes() for f in p.rglob("*") if f.is_file()}
    current=tree(out/"inputs")
    ref=tree(REF/"fit01/inputs")
    assert current.keys()==ref.keys()
    assert {n for n in current if current[n]!=ref[n]}==set(EDITS)|{"sink-program.hex"}
    for n in EDITS:assert current[n]==patch(n,ref[n])
    old=cart(contents(REF/"fit01/inputs"))
    image=cart(contents(out/"inputs"))
    assert digest(old)==read(Path("analysis/nes-window1260.json"))["board"]["sha256"]
    assert image==optimize(old)
    assert decode(image)==decode(old) and decode(image)[0xddf:0xde3].hex()=='c9ecb010'
    return fit_report(out,current,old,image,len(idle_code()))

def fit_report(out,current,old,image,size):
    fit=out/"output_files"
    assert "0 errors" in (out/"compile.log").read_text(errors="replace")
    summary=(fit/"board.fit.summary").read_text()
    assert "Fitter Status : Successful" in summary and "Lite Edition" in summary
    def count(name):return int(re.search(name+r" : ([\d,]+)",summary)[1].replace(",",""))
    m9k=re.search(r"; M9Ks +; (\d+) / 56",(fit/"board.fit.rpt").read_text(errors="replace"))[1]
    sta=(fit/"board.sta.summary").read_text()
    rpt=(fit/"board.sta.rpt").read_text(errors="replace")
    ports={kind:list(map(int,re.search(r"Unconstrained "+kind+r" Ports +; +(\d+) +; +(\d+)",rpt).groups()))
           for kind in ("Input","Output")}
    slacks={}
    for kind in ("Setup","Hold","Recovery","Removal","Minimum Pulse Width"):
        values=re.findall(r"Model "+kind+r" [^\n]+\nSlack : ([-.\d]+)",sta)
        slacks[kind]=min(map(float,values))
    assert min(slacks.values())>=0
    return dict(sha256=digest(image),old=digest(old),idle_bytes=size,inputs=len(current),
                rtl={k:digest(current[k]) for k in EDITS},le=count("Total logic elements"),
                comb=count("Total combinational functions"),registers=count("Total registers"),
                m9k=int(m9k),unconstrained_ports_setup_hold=ports,slack_ns=slacks,scope="Constrained paths only. Console / SRAM pins not fully constrained.")

def bus(d):
    log=(d/"vsim.log").read_text(errors="replace")
    markers=["ROM1245 reads=32768","REJOIN1249 grants=2 proofs=16384 polls=801 packets=195",
             "PASS1248 proof=8192 direct=907 records=20","PASS1261 hints=197 pad=1 stop_ready=1 bad_crc=1",
             "PASS1244 packets=98 bytes=6816 ack=2 exit=7 crc=1","Errors: 0,"]
    assert all(x in log for x in markers)
    assert len((d/"egress.tsv").read_bytes().splitlines())==195
    ref=ROOT/"bus01"
    for name,src in (("feedback.txt",d),("wire.txt",ROOT.parent/"nes-window1249/bus01")):
        assert (src/name).read_bytes()==(ref/name).read_bytes()
    assert (d/"egress.tsv").read_text()==(ROOT.parent/"nes-window1249/bus01/arrivals.tsv").read_text()
    wire=(ref/"wire.txt").read_bytes().splitlines()
    assert next(x.split()[0] for x in wire if x.split()[1]==b"e1")==b"31"
    return dict(checks=markers,transactions=len(wire),feedback=digest((d/"feedback.txt").read_bytes()))

def controls(d,data):
    rows=[(int(t),k) for i,t,k,_ in inspect(d) if i=="1"]
    permit=next(t for t,k in rows if k=="permit")
    first=next(t for t,k in rows if k=="first")
    due=int((d/"970/overlap.txt").read_text().split()[2])
    trace=[(t,k) for t,k in rows if permit<=t<first and k in ("permit","poll","joint","status")]
    count=Counter(k for t,k in trace)
    # The old metric was polls minus one. The last read may now be $6003.
    assert data.pop("first_empty")+1==count["poll"]
    t,last=trace[-1]
    assert last in ("poll","joint") and due<=t<first
    probes=[t for t,k in trace if k in ("poll","joint")]
    gaps=[b-a for a,b in zip(probes,probes[1:])]
    samples=count["poll"]+count["joint"]
    data["reads"]=dict(count,max_probe_gap=max(gaps),gaps_over_hint=sum(g>1963 for g in gaps),
                       empty_6000=count["poll"]-int(last=="poll"),
                       empty_ready_samples=samples-1,control_without_permit=samples+count["status"],
                       all_control=len(trace),ready_port=last,accepted_to_first_clocks=first-due)
    return data

def beam_gate(trial,after):
    # A late beam sample is legal only when the receiver defers BOTH
    # palette and OAM. Check the actual branch, frame and upload line.
    after["beam_to_upload"]=[]
    for t in timeline(trial):
        g=t["g"]
        with (trial/str(g-g%2)/"window.csv").open() as f:
            rows={r["event"]:r for r in csv.DictReader(f) if int(r["g"])==g%2+1}
        start=rows["final212"]
        upload=rows["final_upload212_same_blank212"]
        beam=t["beam"][-1]
        assert int(upload["frame"])==t["frame"]==int(start["frame"])+int(beam>=236)
        assert (225<=int(upload["line"])<=235 if beam<236 else int(upload["line"])==225)
        assert int(upload["line"])<=t["line"]<=246
        after["beam_to_upload"].append([beam,int(upload["line"])])

def compare(root,lead,delay,hw):
    key=f"{delay}-{lead}"
    ref=REF/"edge"/key
    trial=root/"edge"/key
    before=controls(ref,spans(ref,hw["old"]))
    after=controls(trial,spans(trial,hw["sha256"]))
    assert before["fields"]==after["fields"]
    for k in ("max_probe_gap","empty_6000","control_without_permit","all_control","accepted_to_first_clocks"):
        assert before["reads"][k]>after["reads"][k]
    for g in ("970","972"):
        def ready(f):
            start,_,due=map(int,(f/g/"overlap.txt").read_text().split())
            return due-start
        assert ready(ref)==ready(trial)
        verify_tiles(trial/g,ref/g,672 if g=="970" else 448)
    beam_gate(trial,after)
    delta={k:round(after[k]-before[k],4) for k in ("first_payload_ms","first_to_ack973_ms","retry_wait_ms")}
    assert delta["first_payload_ms"]<0
    print(lead,delay,delta,before["reads"],after["reads"],flush=True)
    return dict(before=before,after=after,delta_ms=delta)

def phase(root,lead,hw):
    cases={delay:compare(root,lead,delay,hw) for delay in (0,1000)}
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
    direct.update(first_delta_1260=direct["first_ack"]-ref["first_ack"],handoff_before_origin=-t)
    inputs=pressure(lead,ROOT)
    assert inputs["release"]<=35102
    return dict(input1252=inputs,direct=direct,delay_us=cases,stop=stop,damage=damage)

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
                board=hw,bus=bus(root/"bus02"),mail=arm["mail"],menu_crc32=arm["menu_crc32"],
                phases={lead:phase(root,lead,hw) for lead in (6,24)})
    Path("analysis/nes-window1261.json").write_bytes((json.dumps(result,indent=2)+"\n").encode())

if __name__=="__main__":report(Path(sys.argv[1]))
