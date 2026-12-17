# SPDX-License-Identifier: MIT
"""Match sector sequence, ARM spans, independent recovery checks and 69 timed frames."""
from report_nes_tile1257 import (Path,sys,hashlib,json,read,ROOT,OLD,measure,check_pages,ms,pressure,
                                 warm,timeline,verify_tiles,cart,contents)
from report_nes_card1255 import pins
from replay_nes_gpio1258 import BASE,pace
from schedule_nes_overlap1251 import HZ
from math import ceil

def digest(data):
    return hashlib.sha256(data).hexdigest()

def timing(d,sha,profile,delay):
    stats=measure(d,sha,True)
    rows=(d/"read.log").read_text().splitlines()
    io=read(profile/"arm.json")
    assert io["delay_us"]==delay
    for g,line,idx in zip(("970","972"),rows,("0","100"),strict=True):
        start,poll,due=map(int,(d/g/"overlap.txt").read_text().split())
        _,n,first=map(int,line.split())
        calls=io["sector_calls"][idx]
        pin=ceil(HZ*(io["pin_insns"]+28*delay)*calls/28000000)
        assert first>=max(due,poll) and due-start>pin
        stats[g]=dict(ready_ms=ms(due-start),card_ms=ms(pin),other_ms=ms(due-start-pin),
                      wait_ms=ms(first-due),first_poll_ms=ms(poll-start),empty=n-1)
    stats["fields"]=[r["frame"] for r in timeline(d)]
    return stats

def compare(root,lead,delay,image):
    key=f"{delay}-{lead}"
    ref=BASE/"cpu03"/key
    trial=root/"gpio"/key
    a=timing(ref,digest(image),OLD/f"fast/sd{delay}",delay)
    b=timing(trial,digest(image),root/f"fast/sd{delay}",delay)
    c=timing(root/"paced"/key,digest(pace(image)),root/f"fast/sd{delay}",delay)
    for field in ("first_payload_ms","first_empty","first_to_ack973_ms"):
        assert b[field]<a[field]
    assert b["970"]["other_ms"]==a["970"]["other_ms"] and b["970"]["wait_ms"]<a["970"]["wait_ms"]
    assert c["first_empty"]>b["first_empty"] and c["first_to_ack973_ms"]>=b["first_to_ack973_ms"]
    assert all(x<y for x,y in zip(b["fields"],a["fields"],strict=True))
    for g in ("970","972"):
        verify_tiles(trial/g,ref/g,672 if g=="970" else 448)
    print(lead,delay,b["970"],b["first_to_ack973_ms"])
    return dict(before=a,after=b,shorter_poll_control=c)

def phase(root,lead,image):
    cases={n:compare(root,lead,n,image) for n in (0,1000)}
    fault=root/f"gpio/fault-{lead}"
    injected=[line.split() for line in (fault/"init.log").read_text().splitlines()]
    for n,where in (("1",0x2000),("2",0x3ab3)):
        events=[(k,int(v)) for i,_,k,v in injected if i==n]
        assert events.index(("damage",where))<events.index(("8000",0))<events.index(("first",0))
    stop=read(root/f"stop-{lead}.json")
    assert all(0<stop[str(n)]<4096 for n in (1,7,8))
    assert len(stop["idle"])==2 and all(0<x["latched"]<x["halted"]<4096 for x in stop["idle"])
    direct=warm(lead,root/"final")
    ref=warm(lead,BASE/"final")
    assert direct["intervals"]==68 and direct["max_line"]<=246 and direct["last_ack"]<=ref["last_ack"]
    pc,t=map(int,(root/f"final/keys01/switch-{lead}.log").read_text().splitlines()[-1].split())
    assert pc==0xa000 and t<0
    direct.update(first_delta_1257=direct["first_ack"]-ref["first_ack"],handoff_before_origin=-t)
    return dict(input1252=pressure(lead,ROOT),direct=direct,delay_us=cases,stop=stop,
                damage=check_pages(fault,digest(image)))

def report(root):
    link=read(root/"link01/link.json")["candidate"]
    assert read(root/"irq.json")["margin"]>0 and link["free"]>=0 and digest((root/"link01/candidate/firmware.stm").read_bytes())==link["sha"]
    assert (root/"link-pins.json").read_bytes()==(ROOT/"link-pins.json").read_bytes()
    board=read(Path("analysis/nes-window1257.json"))["board"]
    image=cart(contents(BASE/"fit01/inputs"))
    assert digest(image)==board["sha256"]
    edges=read(root/"edges.json")
    checks=[pins(d/"fast") for d in (OLD,root)]
    assert all(x["pulses"]==1040 and x["barrier_nop_pairs"]==2080 for x in edges)
    assert edges[0]["begin_to_end"]-edges[1]["begin_to_end"]==checks[0]["charge"]-checks[1]["charge"]>0
    for delay in (0,1000):
        base=OLD/f"fast/sd{delay}"
        cur=root/f"fast/sd{delay}"
        io=read(cur/"arm.json")
        assert io["receipts"]==198 and not io["warning"] and io["pin_insns"]==checks[1]["charge"]
        assert io["mail"]==["7a00ff","7a07f801fe"] and io["menu_crc32"]=="0xc014b571"
        assert io["reads"]["0"]["distinct"]==io["reads"]["0"]["calls"]==778
        for f in ("reads.json","fast/970/cycles.json","fast/972/cycles.json","fast/trace970.json","fast/trace972.json"):
            assert read(cur/f)==read(base/f)
    stops=read(root/"guards.json")
    assert [s["restarted"] for s in stops["stops"]]==[True,True,False]
    assert len(stops["expiry"])==5 and not any(s["new_packets"] for s in stops["expiry"].values())
    vectors=read(root/"vectors.json")
    assert vectors["basis"]==80 and len(vectors["pages"])==12
    boot=read(root/"first02/cost.json")
    assert boot["mail"]==io["mail"] and boot["counts"]==read(OLD/"first02/cost.json")["counts"]
    results=dict(scope="Cortex-M4 link, pin callbacks and Mesen, 84 MHz CPI3, CMD17 stub replaced once per read. 1257 board unchanged. No hardware SD, electrical timing, BASE scanout or FPS.",
                 flash=link,board1257=board,cmd17=checks,edges=edges,reads=io["reads"],guards=stops,
                 menu_crc32=io["menu_crc32"],mail=io["mail"],irq_margin=read(root/"irq.json")["margin"],
                 phases={lead:phase(root,lead,image) for lead in (6,24)})
    Path("analysis/nes-window1258.json").write_bytes((json.dumps(results,indent=2)+"\n").encode())

if __name__=="__main__":report(Path(sys.argv[1]))
