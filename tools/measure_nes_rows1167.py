# SPDX-License-Identifier: MIT
"""Speculative row issue, followed by a guarded capture seal and shared bus replay."""
import argparse
import json
import struct
from pathlib import Path

import measure_nes_live1166 as prev
from measure_nes_live1166 import m4, ROOT, sha, UC_HOOK_CODE, master

SOURCE=ROOT/"tools/nes_rows1167.c"
ROOTS=("acknowledge1166","start1167","row1167","check_row1167","objects1167",
       "finish1167","abort1167")


def capture(path):
    events=[]
    objects=[]
    seal=None
    for line in path.read_text().splitlines():
        code,*fields=line.split()
        if code=="obj":
            t,y,i=map(int,fields[:3])
            if i==len(objects):
                objects.append(0)
            objects[i]=int(fields[3],16)
            continue
        if code=="seal":
            seal=int(fields[0])
            continue
        assert code=="line"
        t,y,patch,changed,fine,v,bank,errors,g,count,*cells=map(int,fields)
        assert len(events)==y and count==len(objects)
        events.append(dict(t=t,y=y,patch=patch,changed=changed,fine=fine,
                           column=(v&31)|((v>>5)&32),bank=bank,errors=errors,
                           group=g,objects=tuple(objects),cells=cells))
    assert len(events)==224 and seal>events[-1]["t"]
    return events,seal


def valid(rows,tail):
    # Restricted fast path. A new object, late mask or fine-Y exception vetoes publication.
    expected=0
    for r in rows:
        if r["bank"] or r["errors"] or r["group"]!=expected:
            return False
        prefix=rows[137]["objects"]
        if r["y"]>137 and r["objects"][:len(prefix)]!=prefix:
            return False
        if r["y"]>169 and rows[169]["objects"]!=r["objects"]:
            return False
        if r["patch"]:
            if r["y"]<=169:return False
            continue
        if r["changed"]:
            if len(r["cells"])!=33:return False
            if expected>=24 and tuple(r["cells"])!=tail[33*(expected-24):33*(expected-23)]:
                return False
            expected+=1
    return expected==29


def arm_run(a, before_issue=None):
    out=a.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    assert "ROWS1167 guard prior=165 suffix=165 objects=22/26" in (a.capture/"vsim.log").read_text(errors="replace")
    rows,seal=capture(a.capture/"rows1167.txt")
    extra=("suffix1168","tail1168","finish1168","prefix1168") if a.advance else ()
    m4.build(out,extension=SOURCE,roots=ROOTS+extra)
    arm=m4.Planner(out/"planner.elf",None)
    arm.uc.hook_del(arm.instruction_hook)
    arm.uc.hook_add(UC_HOOK_CODE,arm.hook,begin=0x0800fff0,end=0x0800fff1)
    arm.call("reset285",[])
    arm.uc.mem_write(arm.symbols["palette285"],(a.inputs/"palette.bin").read_bytes())
    page=arm.symbols["video285"]+arm.call("layout285",[0])+2048
    scratch=0x20028000
    objbuf=scratch+512
    previous={}
    for gen in range(905,957):
        path,raw=m4.wire(gen,a.wire)
        arm.uc.mem_write(scratch,raw)
        for fn,args in (("load285",[scratch,len(raw)]),("begin285",[]),("plan285",[4]),
                        ("commit285",[]),("acknowledge1166",[37])):
            if gen==956 and before_issue and fn=="commit285":
                arm.uc.hook_add(UC_HOOK_CODE,arm.hook,begin=0x08000000,end=0x0800ffef)
                arm.uc.ctl_remove_cache(0x08000000,0x0800ffff)
            start=arm.instructions
            assert arm.call(fn,args)==1,(fn,gen)
            if gen==956 and fn in ("commit285","acknowledge1166"):
                previous[fn]=arm.instructions-start
        assert bytes(arm.uc.mem_read(page,1536))==(a.inputs/f"frame{gen}.metadata").read_bytes()[2048:3584]
    tail=struct.unpack("<165H",arm.uc.mem_read(arm.symbols["input285"]+24*66,330))
    assert valid(rows,tail)
    for y,field,change in [(223,"errors",1),(222,"objects",()),(218,"cells",[65535]*33),(2,"patch",1)]:
        bad=rows.copy()
        bad[y]=dict(bad[y],**{field:change})
        assert not valid(bad,tail)
    if before_issue:
        before_issue(previous,rows,seal)
        assert valid(rows,tail)
        return execute(a,arm,out,rows,seal,page,scratch,objbuf,"compact")
    arm.uc.hook_add(UC_HOOK_CODE,arm.hook,begin=0x08000000,end=0x0800ffef)
    arm.uc.ctl_remove_cache(0x08000000,0x0800ffff)
    if not a.advance:
        return execute(a,arm,out,rows,seal,page,scratch,objbuf,"base")
    saved=bytes(arm.uc.mem_read(0x20000000,0x40000))
    ctx=arm.uc.context_save()
    controls={}
    for mode in ("base","obj","suffix","both","compact"):
        arm.uc.context_restore(ctx)
        arm.uc.mem_write(0x20000000,saved)
        result=execute(a,arm,out,rows,seal,page,scratch,objbuf,mode)
        controls[mode]=dict(schedule=schedule(result,3),instructions=result["instructions"],
                            after_169=sum(item["ins"] for item in result["work"]
                                          if item["at"]>=rows[169]["t"]-seal))
    assert controls["base"]["schedule"]["staged"]==18148
    result["controls"]=controls
    result["faults_rejected"]=["suffix miss","late OBJ miss","zero mask","unfinished OBJ",
                               "later exception","object mutation","suffix mutation","early raw row"]
    assert controls["compact"]["schedule"]["staged"]<0
    print(controls)
    (out/"arm.json").write_text(json.dumps(result,indent=2)+"\n")


def execute(a,arm,out,rows,seal,page,scratch,objbuf,mode):
    split=mode in ("obj","both","compact")
    suffix=mode in ("suffix","both","compact")
    work=[]
    def step(name,args,at,n):
        dma=getattr(arm,"dma1173",None)
        if dma:dma.before(name,args,n)
        before=arm.instructions
        rc=arm.call(name,args)
        assert rc==1,(name,args,rc,arm.word("calls285"))
        work.append(dict(name=name,at=at-seal,rx=n,ins=arm.instructions-before))
        if dma:dma.after(work[-1])
    pair=getattr(a,"pair",None)
    if pair:
        step("open1170",[pair-2,*a.shape],rows[0]["t"],0)
    else:
        step("start1167",[37,955],rows[0]["t"],0)
    if mode=="compact" and not pair:
        # Probe the rollback path without charging injected faults to the successful run.
        def reject(fn,args,addr,data):
            ctx=arm.uc.context_save()
            state=bytes(arm.uc.mem_read(0x20000000,0x40000))
            arm.uc.mem_write(addr,data)
            assert arm.call(fn,args)==0,fn
            assert arm.call("abort1167",[])==1
            assert arm.call("finish1168",[1])==0
            arm.uc.mem_write(0x20000000,state)
            arm.uc.context_restore(ctx)
        reject("suffix1168",[],arm.symbols["input285"]+24*66,struct.pack("<H",8191))
    if suffix:
        step("suffix1168",[],rows[0]["t"],0)
    for row in rows:
        t=row["t"]
        if row["cells"] and row["group"]<24:
            g=row["group"]
            arm.uc.mem_write(scratch,struct.pack("<33H",*row["cells"]))
            step("row1167",[scratch,row["column"],g],t,70)
            step("check_row1167",[g],t,0)
        if row["y"]==137:
            front=row["objects"]
            arm.uc.mem_write(objbuf,struct.pack(f"<{len(front)}Q",*front))
            if split:
                step("prefix1168" if mode=="compact" else "objects1167",[objbuf,len(front),137],t,len(front)*8+4)
            else:
                work.append(dict(name="OBJ prefix",at=t-seal,rx=len(front)*8+4,ins=0))
        if row["y"]==169:
            obj=row["objects"]
            tail=obj[len(front):]
            arm.uc.mem_write(objbuf+len(front)*8,struct.pack(f"<{len(tail)}Q",*tail))
            if mode=="compact" and not pair:
                # New late tag, late mask loss and a record not yet at its final row.
                addr=objbuf+len(front)*8
                for bad in ((tail[0]&~8191)|8191,tail[0]&~(255<<38),
                            (tail[0]&~(511<<13))|(169<<13)):
                    reject("tail1168",[objbuf,len(obj),169],addr,struct.pack("<Q",bad))
            step("tail1168" if split else "objects1167",[objbuf,len(obj),169],t,len(tail)*8+4)
            if pair and getattr(a,"side",None):
                prev,fine=a.side[pair]
                arm.uc.mem_write(scratch+1024,prev)
                step("issue1172",[objbuf,len(obj),rows[0]["column"]*8+fine,scratch+1024],t,0)
    if pair:
        step("seal1170",[],seal+work[-1]["at"],0)
        nw,nr=a.shape
        def buf(sym,n):return bytes(arm.uc.mem_read(arm.symbols[sym],n))
        return (work,buf("wire1166",8+4*nw)+buf("check1166",8+2*(nr+nw)),
                buf("output285",arm.word("output_size285")))
    if suffix:
        step("finish1168",[int(split)],seal+work[-1]["at"],0)
    else:
        step("finish1167",[],seal+work[-1]["at"],0)
    def read(name,n):
        return bytes(arm.uc.mem_read(arm.symbols[name],n))
    burst=read("wire1166",160)+read("check1166",132)
    plan=read("output285",arm.word("output_size285"))
    for name,data in (("burst",burst),("plan",plan),("page957",bytes(arm.uc.mem_read(page,1536))),
                      ("page955",(a.inputs/"frame955.metadata").read_bytes()[2048:3584])):
        assert data==(a.baseline/(name+".bin")).read_bytes(),name
        (out/(name+".bin")).write_bytes(data)
    assert arm.call("abort1167",[])==1
    if mode=="compact":
        assert arm.call("finish1168",[1])==arm.call("suffix1168",[])==0
    assert arm.call("finish1167",[])==arm.call("check_row1167",[0])==0
    result=dict(elf=sha(out/"planner.elf"),burst=sha(out/"burst.bin"),plan=sha(out/"plan.bin"),
                row_trace=sha(a.capture/"rows1167.txt"),seal=seal,work=work,
                instructions=sum(r["ins"] for r in work),rx_bytes=sum(r["rx"] for r in work),
                size=(out/"size.log").read_text().splitlines()[-1].split()[:3])
    (out/"arm.json").write_text(json.dumps(result,indent=2)+"\n")
    print(mode,result["instructions"],schedule(result,3),flush=True)
    return result


def schedule(ar,cpi):
    # Single shared SPI. No parallel calls or hidden CPU/SPI overlap.
    cursor=-ar["seal"]
    pending=[]
    peak=0
    for step in ar["work"]:
        cursor=max(cursor,step["at"])
        if step["rx"]:
            pending=[item for item in pending if item[0]>step["at"]]
            pending.append((cursor+master(256*step["rx"]),step["rx"]))
            peak=max(peak,sum(n for _,n in pending))
        cursor+=master(256*step["rx"]+step["ins"]*cpi)
    # Include 4 bytes of overhead per outbound transfer and a final 4B gate.
    staged=cursor+master((292+4+99+4)*256)
    return dict(cpi=cpi,generated=cursor,staged=staged,
                prefix=max(0,staged)+master(4*256),peak_unread_packet_bytes=peak)


def bus(a):
    ar=json.loads((a.arm/"arm.json").read_text())
    assert sha(a.arm/"plan.bin")==ar["plan"]
    if a.advance:
        schedules=[dict(mode=key,**ar["controls"][key]["schedule"])
                   for key in ("compact","both","base")]
        assert ar["controls"]["compact"]["schedule"]==schedule(ar,3)
        result=prev.measure(a,early={x["mode"]:x["prefix"] for x in schedules})
        primary=[row for row in result["trials"] if row["policy"]=="compact"]
        assert len(primary)==2
        for row in primary:
            assert row["period"]==1 and row["line"]<=246 and row["margin"]>=0
            assert row["cancel_map_bytes"]==[0,16] and row["rtl"]["tile_reads"]==144
            assert row["rtl"]["core_reads"]>0 and row["rtl"]["tile_during"]>0
            assert row["ack_clocks"]>row["display_clocks"]
            cold=result["cold_restore"][row["lead"]]
            assert cold["final_status"]==1 and sorted(cold["map_coverage"].values())==[4096,4096]
    else:
        assert "controls" not in ar
        schedules=[schedule(ar,c) for c in (1,2,3)]
        result=prev.measure(a,early={f"cpi{x['cpi']}":x["prefix"] for x in schedules})
    result.update(scope=__doc__,schedule=schedules)
    result["limits"]=result["limits"][:2]+[
        "Page 2048..3583 only, 24 groups, identity fine rows, one palette, immutable CHR",
        "Timed SPI byte costs, modeled CPU ROM competition, conservative serial ARM instruction scenarios",
        "Row taps and speculative E9 storage are diagnostic, not a production SPI endpoint",
        "Origin is geometry seal. Prior acknowledged state assumed ready by first committed row",
        "Legacy cold reset replay is separate from candidate execution"]
    for p in (SOURCE,Path(__file__),ROOT/"tools/nes_planner285.c",ROOT/"tools/test_nes_geometry230.py",
              ROOT/"tests/nes-functional/geometry230_tb.sv",ROOT/"tests/nes-functional/rows1167.svh"):
        result["provenance"][p.name]=sha(p)
    (a.out/"result.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("out","capture","baseline","inputs","wire","arm","rom","board","bin","mesen",
                 "legacy-client-trace","legacy-packets"):
        p.add_argument("--"+name,type=Path,required=name=="out")
    p.add_argument("--advance",action="store_true",help="1168 early suffix and guarded OBJ prefix")
    args=p.parse_args()
    (bus if args.arm else arm_run)(args)
