# SPDX-License-Identifier: MIT
"""Reconcile tile payloads, area, STOP and presentation on matching ARM traces."""
import csv,hashlib,json,re,sys
from pathlib import Path
from report_nes_tail1256 import (ROOT,OLD,board,read,pressure,warm,previous,optimize,
    protect,shorten,verifier,cart,contents,measure,check_pages,ms,timeline)
from replay_nes_tile1257 import BASE,optimize as early

def verify_payload(page,reference,expected):
    raw=(page/"arrivals.tsv").read_bytes()
    assert raw==(reference/"arrivals.tsv").read_bytes()
    pair=(page/"pair.bin").read_bytes()
    assert len(pair)==131072
    totals=[0,0]
    for line in raw.decode().splitlines():
        h,v=map(bytes.fromhex,line.split("\t"))
        if h[0]!=7:continue
        g=int.from_bytes(h[8:10],"little")
        section=h[1]
        assert g in (1,2) and section in (0,1) and len(v)==int.from_bytes(h[14:16],"little")
        offset=int.from_bytes(h[10:12],"little")
        dst=((0,0x4000),(0xc000,0x8000))[g-1][section]+offset
        assert pair[65536+dst:65536+dst+len(v)]==v
        if g==2:
            assert offset==totals[section]
            totals[section]+=len(v)
    assert totals==[1456,expected]
    return totals

def verify_tiles(page,reference,expected,*,ports=False):
    totals=verify_payload(page,reference,expected)
    with (page/"tile532.csv").open() as f:
        tiles=[r for r in csv.DictReader(f) if r["event"]==("port" if ports else "tile")]
    with (page/"window.csv").open() as f:
        rows=[r for r in csv.DictReader(f) if r["g"]=="2"]
    def at(r):return int(r["clock"])
    def stamp(r):return [int(r[k]) for k in ("frame","line")]
    [seal]=[r for r in rows if r["op"]=="3" and r["event"]=="load"]
    pos=[0,0]
    dma=[]
    for tile in tiles:
        dest=int(tile["dst"])
        typ=int(dest<0xc000)
        size=int(tile["n"])
        assert dest==(0xc000,0x8000)[typ]+pos[typ]
        pos[typ]+=size
        ready=[r for r in rows if r["op"]=="7" and int(r["section"])==typ and r["event"]=="ack"]
        last=ready[(pos[typ]-1)//224]
        if ports:
            [start]=[r for r in rows if r["event"]=="ppu_dma" and at(r)==at(tile)]
            assert int(tile["other"])==0x7f and int(tile["src"])==(dest^0x4000)
        else:
            start=next(r for r in rows if r["event"]=="ppu_dma" and at(r)>at(tile))
        end=next(r for r in rows if r["event"]=="ppu_last" and at(r)>at(start))
        assert at(last)<at(tile)<=at(start)<at(end)<at(seal)
        assert start["op"]=="-1" and int(start["value"])==size
        assert start["frame"]==end["frame"] and 225<=int(start["line"])<=int(end["line"])<261
        dma.append(dict(section=("BG","OBJ")[typ],size=size,accepted=stamp(last),start=stamp(start),
                        end=stamp(end),ack_to_dma=at(start)-at(last)))
    assert pos==totals
    return dma

def compare(root,delay,lead,sha,image):
    key=f"{delay}-{lead}"
    ref=BASE/"cpu01"/key
    trial=root/"cpu03"/key
    old=measure(ref,hashlib.sha256(image).hexdigest(),True)
    new=measure(trial,sha,True)
    def warnings(d):
        return set(re.findall(r"Uninitialized memory read: (\S+)",(d/"mesen.log").read_text(errors="replace")))
    assert warnings(ref)==warnings(trial)
    fields={}
    for name,mode in (("cpu01","sole"),("cpu02","later")):
        folder=root/name/key
        check_pages(folder,hashlib.sha256(early(image,mode)).hexdigest())
        fields[mode]=[r["frame"] for r in timeline(folder)]
    rows=[]
    for a,b in zip(timeline(ref),timeline(trial),strict=True):
        g=b["g"]
        assert a["g"]==g and b["line"]<=246 and b["beam"][-1]<=236
        saved=a["frame"]-b["frame"]
        assert saved==(0,1,1,2)[g-970]
        row=dict(g=g,fields_saved=saved,ack_gain_ms=ms(a["ack"]-b["ack"]),
                 before=[a["frame"],a["line"]],after=[b["frame"],b["line"]])
        if g%2:
            folder=str(g-1)
            row["early"]=verify_tiles(trial/folder,ref/folder,672 if g==971 else 448)
            assert row["ack_gain_ms"]>0
        rows.append(row)
    gain=round(old["first_to_ack973_ms"]-new["first_to_ack973_ms"],4)
    assert gain>0
    print(lead,delay,gain,fields)
    return dict(before=old,after=new,gain_ms=gain,controls=fields,rows=rows)

def phase(root,lead,sha,image):
    results={n:compare(root,n,lead,sha,image) for n in (0,1000)}
    fault=root/f"cpu03/fault-{lead}"
    injected=[line.split() for line in (fault/"init.log").read_text().splitlines()]
    for n,where in (("1",0x2000),("2",0x3ab3)):
        events=[(k,int(v)) for i,_,k,v in injected if i==n]
        assert events.index(("damage",where))<events.index(("8000",0))<events.index(("first",0))
    stop=read(root/f"stop-{lead}.json")
    assert all(0<stop[str(n)]<4096 for n in (1,7,8))
    assert len(stop["idle"])==2 and all(0<x["latched"]<x["halted"]<4096 for x in stop["idle"])
    direct=warm(lead,root/"final")
    ref=warm(lead,BASE/"final")
    assert all(direct[k]==ref[k] for k in ("intervals","max_line","last_ack"))
    def events(base):
        path=base/f"final/keys01/s1-p{lead}-c1/events"
        return [list(map(int,s.split())) for s in path.read_text().splitlines()]
    deltas=[b[7]-a[7] for a,b in zip(events(BASE),events(root),strict=True)]
    assert len(deltas)==69 and max(map(abs,deltas))<1364
    pc,t=map(int,(root/f"final/keys01/switch-{lead}.log").read_text().splitlines()[-1].split())
    assert pc==0xa000 and t<0
    direct.update(first_ack_delta=deltas[0],changed=sum(t!=0 for t in deltas),
                  min_delta=min(deltas),max_delta=max(deltas),handoff_before_origin=-t)
    inputs=pressure(lead,ROOT)
    assert inputs["release"]<=35102
    return dict(reused_input1252=inputs,direct=direct,delay_us=results,stop=stop,damage=check_pages(fault,sha))

def report(root):
    hw=board(root/"fit01",lambda b:early(shorten(protect(optimize(previous(b))))),verifier)
    image=cart(contents(BASE/"fit01/inputs"))
    old=hashlib.sha256(image).hexdigest()
    assert old==read(Path("analysis/nes-window1256.json"))["board"]["sha256"]
    masks=read(root/"masks.json")
    assert masks==dict(cases=148,descriptor_cases=5,bytes_per_case=2048)
    edge=[list(map(int,s.split())) for s in (root/"bound.log.trace").read_text().splitlines()]
    assert [r[0] for r in edge]==list(range(1,10))
    assert [r[2] for r in edge]==[1,0,0,0,0,0,1,0,0]
    assert edge[0][1]==243 and edge[0][4]<261 and edge[2][3]==2 and edge[3][3]==1
    arm=read(Path("analysis/nes-window1255.json"))
    assert hashlib.sha256((OLD/"link01/candidate/firmware.stm").read_bytes()).hexdigest()==arm["flash"]["sha"]
    assert (OLD/"link-pins.json").read_bytes()==(ROOT/"link-pins.json").read_bytes()
    for delay in (0,1000):
        io=read(OLD/f"fast/sd{delay}/arm.json")
        assert io["receipts"]==198 and io["mail"]==arm["mail"] and io["menu_crc32"]==arm["menu_crc32"]
    phases={lead:phase(root,lead,hw["sha256"],image) for lead in (6,24)}
    result=dict(scope="Fitted ROM in Mesen, 1255 ARM CMD17 / menu traces and 1252 input pressure reused. No physical SD, FPS or BASE scanout.",
                board=hw,prior_rom=old,isolated=masks,edge_columns="case latch transfers status_reads return_line return_h",
                edge=edge,reused_arm=arm["flash"],phases=phases)
    Path("analysis/nes-window1257.json").write_bytes((json.dumps(result,indent=2)+"\n").encode())

if __name__=="__main__":report(Path(sys.argv[1]))
