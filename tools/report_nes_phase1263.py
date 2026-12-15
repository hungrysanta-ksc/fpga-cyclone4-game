# SPDX-License-Identifier: MIT
"""Check address coverage, actual controller work and matched 1261/1262 recovery clocks."""
import csv,json,sys
from pathlib import Path
from replay_nes_phase1263 import BASE
from report_nes_edge1262 import (board,bus,check_pages,digest,pressure,read,timeline,
                                 verify_tiles,warm,ROOT,PREV)
from schedule_nes_overlap1251 import HZ

DELAYS=(0,700,1400,4200,8400)
HOLDS=(0,4,12)

def rows(path):
    with path.open() as f:return list(csv.DictReader(f))

def clock(r):return int(r["clock"])

def controller(page,hold,first,last):
    trace=rows(page/"pad.csv")
    busy=[r for r in trace if r["event"]=="hold"]
    assert bool(busy)==bool(hold)
    assert all(int(r["line"])<hold and not int(r["value"])&0x81 for r in busy)
    events=[r for r in trace if r["event"]!="hold"]
    assert len(events)==2*(last-first)
    waits=[]
    for frame,a,b in zip(range(first,last),events[::2],events[1::2]):
        assert a["event"]=="read" and b["event"]=="send"
        assert frame==int(a["frame"])==int(b["frame"])
        assert int(a["line"])>=hold and clock(a)<clock(b) and int(b["value"])==0
        waits.append(int(a["line"]))
    return [min(waits),max(waits),len(waits)]

def sample(root,v,lead,delay,hold,sha,*,begin=None):
    d=root/f"{v}-{lead}-{delay}-{hold}"
    src=BASE[v]/f"edge/0-{lead}"
    lines,_=check_pages(d,sha)
    gen=timeline(d)
    assert lines==[g["line"] for g in gen] and all(225<=x<=246 for x in lines)
    assert [x.split()[0] for x in (d/"switch.log").read_text().splitlines()][-6:]==[
        "verify","second_stop","fallback","grant","verify","resume"]
    for page,n in (("970",672),("972",448)):
        verify_tiles(d/page,src/page,n,ports=True)
        if begin is None and not delay and not hold:
            for name in ("window.csv","seal528.csv","receipts.bin"):
                assert (d/page/name).read_bytes()==(src/page/name).read_bytes()
    page=d/"970"
    pad=controller(page,hold,gen[0]["frame"],gen[1]["frame"])
    events=rows(page/"window.csv")
    def one(i,key):
        [x]=[e for e in events if int(e["index"])==i and e["event"]==key]
        return x
    if begin is None:begin=1215951
    gap=clock(one(51,"load"))-clock(one(50,"ack"))-begin-delay
    assert 0<=gap<2048
    seal=one(100,"load")
    ports=[r for r in rows(page/"tile532.csv") if r["event"]=="mapport"]
    pos=0
    dma=[]
    for r in ports:
        n=int(r["n"])
        assert int(r["src"])==0xd000+pos and int(r["dst"])==0xa000+pos and int(r["other"])==127
        [i]=[j for j,x in enumerate(events) if x["event"]=="ppu_dma" and clock(x)==clock(r)]
        start=events[i]
        end=next(x for x in events[i+1:] if x["event"] in ("ppu_dma","ppu_last"))
        assert end["event"]=="ppu_last" and int(start["value"])==n and start["g"]==end["g"]=="2"
        assert 225<=int(start["line"])<=int(end["line"])<261 and start["frame"]==end["frame"]
        assert clock(end)-clock(start)>=8*n
        dma.append([int(start["frame"]),int(start["line"]),int(end["line"]),n])
        pos+=n
    assert pos==4096 and dma[-1][-1]>=640
    pre=clock(end)<clock(seal) and start["op"]=="-1"
    if pre:
        # Selection uses the earlier beam latch. A DMA can start after 252.
        beam=rows(page/"budget685.csv")
        assert len(beam)==len(ports)
        for latch,port in zip(beam,ports):
            assert 225<=int(latch["line"])<=252
            assert 0<clock(port)-int(latch["latch_clock"])<3*1364
            assert int(latch["bytes"])==int(port["n"])
    origin=int((page/"overlap.txt").read_text().split()[0])
    return dict(pad=pad,begin_wait=gap,map_dma=dma,pre_seal=pre,
                seal_line=int(seal["line"]),beam=gen[1]["beam"][-1],
                fields=[g["frame"] for g in gen],lines=lines,ack973=gen[-1]["ack"]-origin)

def pairs(root,lead,hw):
    result=[]
    for delay in DELAYS:
        for hold in HOLDS:
            pair=[sample(root,v,lead,delay,hold,hw[key]) for v,key in ((1261,"old"),(1262,"sha256"))]
            old,new=pair
            delta=old["ack973"]-new["ack973"]
            print(lead,delay,hold,new["map_dma"][-1],new["fields"],delta,flush=True)
            result.append(dict(delay=delay,hold=hold,old=old,new=new,gain=delta))
    return result

def phase(root,lead,hw):
    samples=pairs(root,lead,hw)
    inputs=pressure(lead,ROOT)
    assert inputs["release"]<=35102
    cuts=read(root/f"cuts-{lead}.json")
    assert set(cuts)=={"0","1","7","8"} and all(0<t<4096 for t in cuts.values())
    direct=warm(lead,root/"final")
    ref=warm(lead,BASE[1262]/"final")
    assert direct["last_ack"]==ref["last_ack"] and direct["intervals"]==68
    pc,t=map(int,(root/f"final/keys01/switch-{lead}.log").read_text().splitlines()[-1].split())
    assert pc==0xa000 and t<0
    direct["handoff_before_origin"]=-t
    gain=[r["gain"] for r in samples]
    baseline=samples[0]["new"]["ack973"]
    for r in samples:
        new=r["new"]
        assert new["pre_seal"] and new["map_dma"][-1][0]<=77
        assert new["fields"]==[70,78,93,101] and r["gain"]>0
        r["delta_nominal"]=new["ack973"]-baseline
    direct["first_delta"]=direct["first_ack"]-ref["first_ack"]
    return dict(input1252=inputs,cuts=cuts,direct=direct,min_gain=min(gain),max_gain=max(gain),
                earlier_fields=sum(r["new"]["fields"][-1]<r["old"]["fields"][-1] for r in samples),
                samples=samples)

def report(root):
    base=BASE[1262]
    hw=board(base/"fit01")
    prev=read(Path("analysis/nes-window1262.json"))
    assert hw["sha256"]==prev["board"]["sha256"] and bus(base/"bus01")==prev["bus"]
    assert hw["old"]==read(Path("analysis/nes-window1261.json"))["board"]["sha256"]
    arm=read(Path("analysis/nes-window1258.json"))
    assert digest((PREV/"link01/candidate/firmware.stm").read_bytes())==arm["flash"]["sha"]
    assert (PREV/"link-pins.json").read_bytes()==(ROOT/"link-pins.json").read_bytes()
    for delay in (0,1000):
        io=read(PREV/f"fast/sd{delay}/arm.json")
        assert io["receipts"]==198 and not io["warning"]
        assert io["mail"]==prev["mail"]==["7a00ff","7a07f801fe"]
        assert io["menu_crc32"]==prev["menu_crc32"]=="0xc014b571"
    data=dict(scope="Mesen. 971 added input completion delay in master clocks after source release. Controller busy until line hold. Separate 905/906 recovery and 69 direct frames at 8400/12. Rechecked stored 1252 pressure, 1258 menu and 1262 bus/FIT. No physical SD or FPS.",
              columns="pad = first active scanline min/max/count. map_dma = field/start/end/bytes in address order. ACK from initial STOP. Gain = 1261 minus 1262.",
              hz=HZ,rom=[hw["old"],hw["sha256"]],menu_crc32=prev["menu_crc32"],
              phases={str(i):phase(root,i,hw) for i in (6,24)})
    path=Path("analysis/nes-window1263.json")
    # Keep one case on each line so the matrix stays readable in a diff.
    text=json.dumps(data).replace('{"delay":', '\n    {"delay":').replace('{"input1252":','\n  {"input1252":')
    text="\n".join(line.rstrip() for line in text.splitlines())
    assert json.loads(text)==data
    path.write_bytes((text+"\n").encode())

if __name__=="__main__":report(Path(sys.argv[1]))
