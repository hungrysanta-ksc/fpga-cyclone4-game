# SPDX-License-Identifier: MIT
"""Recover two whole banks twice, then compare fixed-origin direct display."""
import csv,hashlib,json,re,sys
from pathlib import Path
from report_nes_card1255 import (ROOT,board,read,pressure,warm,previous,optimize,protect,
                                 verifier,cart,contents,measure,check_pages,ms)
from replay_nes_tail1256 import OLD
from build_nes_tail1256 import optimize as shorten

def timeline(d):
    result=[]
    for g in (970,972):
        page=d/str(g)
        with (page/"window.csv").open() as f:events=list(csv.DictReader(f))
        with (page/"seal528.csv").open() as f:transfers=list(csv.DictReader(f))
        for i in ("1","2"):
            def one(rows,name):
                [r]=[a for a in rows if a["g"]==i and a["event"]==name and a.get("op","3")=="3"]
                return r
            def t(row):return int(row["clock"])
            start=one(events,"final212")
            upload=one(events,"final_upload212_same_blank212")
            reveal=one(events,"reveal")
            ack=one(events,"ack")
            raw=one(transfers,"raw_enter")
            dma=[r for r in transfers if r["g"]==i and r["event"]=="dma" and t(r)>t(raw)]
            assert [(int(r["port"]),int(r["bytes"])) for r in dma]==[(24,64)]*6+[(24,32)]*2+[(34,512),(4,544)]
            assert t(dma[7])<t(start)<t(upload)<t(dma[8])<t(dma[9])<t(reveal)<t(ack)
            last=[r for r in events if r["event"]=="ppu_last" and t(upload)<t(r)<t(reveal)]
            # ppu_last is logged only after the first visible generation.
            # The legacy receiver checks actual CGRAM and OAM for both.
            if i=="1":assert not last
            else:assert len(last)==2 and t(dma[8])<t(last[0])<t(dma[9])<t(last[1])
            assert int(reveal["line"])<=246 and upload["frame"]==reveal["frame"]
            samples=[r for r in transfers if r["g"]==i and r["event"]=="latch" and t(start)<t(r)<t(upload)]
            result.append(dict(g=g+int(i)-1,raw_to_final=t(start)-t(raw),tail=t(reveal)-t(upload),
                               beam=[int(r["line"]) for r in samples],frame=int(reveal["frame"]),
                               line=int(reveal["line"]),ack=t(ack)))
    return result

def compare(root,delay,lead,sha,prior):
    key=f"{delay}-{lead}"
    ref=OLD/"fast/cpu02"/key
    test=root/"cpu01"/key
    old=measure(ref,prior,True)
    new=measure(test,sha,True)
    def warnings(d):
        return set(re.findall(r"Uninitialized memory read: (\S+)",(d/"mesen.log").read_text(errors="replace")))
    assert warnings(test)==warnings(ref)
    rows=[]
    for a,b in zip(timeline(ref),timeline(test),strict=True):
        assert b["g"]==a["g"] and b["raw_to_final"]<a["raw_to_final"] and b["tail"]<a["tail"]
        assert b["beam"] and b["frame"]<a["frame"] and b["ack"]<a["ack"]
        rows.append(dict(before=a,after=b,fields_saved=a["frame"]-b["frame"],ack_gain=ms(a["ack"]-b["ack"])))
    gain=round(old["first_to_ack973_ms"]-new["first_to_ack973_ms"],4)
    assert gain>0
    print(lead,delay,gain,[(v["after"]["raw_to_final"],v["after"]["tail"],v["fields_saved"]) for v in rows])
    return dict(before=old,after=new,gain_ms=gain,rows=rows,existing_uninitialized_addresses=len(warnings(test)))

def phase(root,lead,sha,prior,control):
    results={n:compare(root,n,lead,sha,prior) for n in (0,1000)}
    d=root/f"cpu02/0-{lead}"
    check_pages(d,control)
    extra=timeline(d)
    assert extra[1]["frame"]>=results[0]["rows"][1]["after"]["frame"]
    fault=root/f"cpu01/fault-{lead}"
    injected=[line.split() for line in (fault/"init.log").read_text().splitlines()]
    for n,where in (("1",0x2000),("2",0x3ab3)):
        events=[(k,int(v)) for i,_,k,v in injected if i==n]
        assert events.index(("damage",where))<events.index(("8000",0))<events.index(("first",0))
    stop=read(root/f"stop-{lead}.json")
    assert all(0<stop[str(n)]<4096 for n in (1,7,8))
    assert len(stop["idle"])==2 and all(0<x["latched"]<x["halted"]<4096 for x in stop["idle"])
    direct=warm(lead,root/"final")
    ref=warm(lead,OLD/"final")
    assert all(direct[k]==ref[k] for k in ("intervals","max_line","last_ack"))
    def events(base):
        path=base/f"final/keys01/s1-p{lead}-c1/events"
        return [list(map(int,s.split())) for s in path.read_text().splitlines()]
    deltas=[b[7]-a[7] for a,b in zip(events(OLD),events(root),strict=True)]
    direct.update(first_ack_delta=deltas[0],changed=sum(t!=0 for t in deltas),
                  min_delta=min(deltas),max_delta=max(deltas))
    assert max(map(abs,deltas))<1364
    pc,t=map(int,(root/f"final/keys01/switch-{lead}.log").read_text().splitlines()[-1].split())
    assert pc==0xa000 and t<0
    direct["handoff_before_origin"]=-t
    return dict(reused_input1252=pressure(lead,ROOT),direct=direct,delay_us=results,stop=stop,
                damage=check_pages(fault,sha),rejected_control_971=extra[1])

def report(root):
    hw=board(root/"fit01",lambda b:shorten(protect(optimize(previous(b)))),verifier)
    image=cart(contents(OLD/"fit01/inputs"))
    old=hashlib.sha256(image).hexdigest()
    control=hashlib.sha256(shorten(image,control=True)).hexdigest()
    masks=read(root/"masks.json")
    assert masks==dict(cases=148,descriptor_cases=5,bytes_per_case=2048)
    arm=read(Path("analysis/nes-window1255.json"))
    assert old==arm["board"]["sha256"]
    assert hashlib.sha256((OLD/"link01/candidate/firmware.stm").read_bytes()).hexdigest()==arm["flash"]["sha"]
    assert (OLD/"link-pins.json").read_bytes()==(ROOT/"link-pins.json").read_bytes()
    phases={lead:phase(root,lead,hw["sha256"],old,control) for lead in (6,24)}
    result=dict(scope="Mesen recovery on fitted ROM. Same 1255 ARM, SD/menu and modeled CMD17 timing, 1252 input traces. Direct origin field 86. No physical SD or BASE display.",
                board=hw,prior_rom=old,isolated=masks,reused_arm=arm["flash"],phases=phases)
    Path("analysis/nes-window1256.json").write_bytes((json.dumps(result,indent=2)+"\n").encode())

if __name__=="__main__":report(Path(sys.argv[1]))
