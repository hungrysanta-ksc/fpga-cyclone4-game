# SPDX-License-Identifier: MIT
"""Reconcile two STOP entries with fixed ARM arrivals and measured SNES clocks."""
from pathlib import Path
import json,sys
from report_nes_tile1257 import (ROOT,board,read,pressure,warm,previous,optimize,
    protect,shorten,early,cart,contents,measure,check_pages,ms,timeline,verify_tiles)
from report_nes_gpio1258 import timing,digest,BASE
from build_nes_init1259 import optimize as init,verifier

PREV=BASE.parent/"nes-window1258"

def inspect(d):
    checked=[list(map(int,line.split())) for line in (d/"checked.log").read_text().splitlines()]
    assert [(i,n) for i,_,n in checked]==[(1,8192),(2,8192)]
    rows=[line.split() for line in (d/"init.log").read_text().splitlines()]
    for n,t,_ in checked:
        log=[(int(x),k) for i,x,k,_ in rows if int(i)==n]
        # Cold re-entry also reads status before jumping into the receiver.
        permit=min(x for x,k in log if k=="permit")
        first=min(x for x,k in log if k=="first")
        assert (t,"7e2189") in log and t<permit<first
        assert any(k=="poll" and permit<x<first for x,k in log)
    return rows

def spans(d,sha):
    a=measure(d,sha,True)
    rows=inspect(d)
    start,_,due=map(int,(d/"972/overlap.txt").read_text().split())
    clocks={}
    for i,t,k,_ in rows:
        if i=="2":clocks.setdefault(k,int(t))
    assert clocks["9b00"]==start and clocks["first"]>=due
    names=["9b00","9b60","7e2115","7e2183","7e2189","poll","first"]
    stamps=[clocks[k] for k in names]
    assert stamps==sorted(stamps)
    labels=["compare","entry_spc","ppu_setup","vram_init","to_poll","poll_to_payload"]
    # Intersect each CPU interval with the time the packet was actually waiting.
    wait=[max(0,b-max(due,a)) for a,b in zip(stamps,stamps[1:])]
    assert sum(wait)==stamps[-1]-due
    a.update(retry_ready_ms=ms(due-start),retry_wait_ms=ms(sum(wait)),
             retry_wait_parts_ms=dict(zip(labels,map(ms,wait))),
             retry_full_parts_ms=dict(zip(labels,[ms(b-a) for a,b in zip(stamps,stamps[1:])])),
             fields=[r["frame"] for r in timeline(d)])
    return a

def compare(root,lead,delay,image,sha):
    key=f"{delay}-{lead}"
    ref=PREV/"gpio"/key
    trial=root/"edge"/key
    a=timing(ref,digest(image),PREV/f"fast/sd{delay}",delay)
    b=spans(trial,sha)
    controls={}
    for mode in (("ref","dma","joint") if not delay else ("joint",)):
        controls[mode]=spans(root/mode/key,digest(init(image,mode)))
    if not delay:
        assert all(controls["ref"][k]==a[k] for k in ("fields","first_payload_ms","first_to_ack973_ms"))
        assert b["retry_wait_ms"]<controls["dma"]["retry_wait_ms"]<a["972"]["wait_ms"]
        assert b["fields"]==[70,79,94,102] and a["fields"]==[70,79,95,103]
    else:
        assert b["fields"]==a["fields"] and b["retry_wait_ms"]<0.1
    tiles={}
    for g in ("970","972"):
        tiles[g]=verify_tiles(trial/g,ref/g,672 if g=="970" else 448)
        def ready(d):
            start,_,due=map(int,(d/g/"overlap.txt").read_text().split())
            return due-start
        assert ready(trial)==ready(ref)
    assert all(t["line"]<=246 and t["beam"][-1]<=236 for t in timeline(trial))
    gain=round(a["first_to_ack973_ms"]-b["first_to_ack973_ms"],4)
    assert gain>=0 and (delay or gain>16)
    print(lead,delay,b["retry_wait_ms"],gain,flush=True)
    return dict(before=a,after=b,controls=controls,ack_gain_ms=gain,early_tiles=tiles)

def phase(root,lead,image,sha):
    cases={n:compare(root,lead,n,image,sha) for n in (0,1000)}
    damage={}
    for mode,sites in (("fault",(0x2000,0x3ab3)),("match",(0x3aab,0x36dc)),("literal",(0x2001,0x3002))):
        d=root/f"edge/{mode}-{lead}"
        rows=inspect(d)
        for n,where in enumerate(sites,1):
            events=[(k,int(v)) for i,_,k,v in rows if int(i)==n]
            assert events.index(("damage",where))<events.index(("8000",0))<events.index(("first",0))
        damage[mode]=dict(offsets=sites,recovery=check_pages(d,sha))
    stop=read(root/f"stop-{lead}.json")
    assert all(0<stop[str(n)]<4096 for n in (0,1,7,8))
    assert len(stop["idle"])==2 and all(0<x["latched"]<x["halted"]<4096 for x in stop["idle"])
    direct=warm(lead,root/"final")
    ref=warm(lead,PREV/"final")
    assert direct["intervals"]==68 and direct["last_ack"]<=ref["last_ack"]
    pc,t=map(int,(root/f"final/keys01/switch-{lead}.log").read_text().splitlines()[-1].split())
    assert pc==0xa000 and t<0
    direct.update(first_delta_1258=direct["first_ack"]-ref["first_ack"],handoff_before_origin=-t)
    inputs=pressure(lead,ROOT)
    assert inputs["release"]<=35102
    return dict(input1252=inputs,direct=direct,delay_us=cases,stop=stop,damage=damage)

def report(root):
    hw=board(root/"fit01",lambda b:init(early(shorten(protect(optimize(previous(b)))))),
             lambda end:b"".join(verifier(end)))
    image=cart(contents(BASE/"fit01/inputs"))
    arm=read(Path("analysis/nes-window1258.json"))
    assert digest(image)==arm["board1257"]["sha256"] and digest(init(image))==hw["sha256"]
    assert digest((PREV/"link01/candidate/firmware.stm").read_bytes())==arm["flash"]["sha"]
    assert (PREV/"link-pins.json").read_bytes()==(ROOT/"link-pins.json").read_bytes()
    for delay in (0,1000):
        io=read(PREV/f"fast/sd{delay}/arm.json")
        assert io["receipts"]==198 and not io["warning"]
        assert io["mail"]==arm["mail"]==["7a00ff","7a07f801fe"]
        assert io["menu_crc32"]==arm["menu_crc32"]=="0xc014b571"
    result=dict(scope="Mesen receiver, fixed 1258 ARM timings, pin model and menu command. Reused input trace. No physical card, BASE scanout or FPS.",
                board=hw,prior_rom=digest(image),reused_arm=arm["flash"],mail=arm["mail"],
                menu_crc32=arm["menu_crc32"],phases={n:phase(root,n,image,hw["sha256"]) for n in (6,24)})
    Path("analysis/nes-window1259.json").write_bytes((json.dumps(result,indent=2)+"\n").encode())

if __name__=="__main__":report(Path(sys.argv[1]))
