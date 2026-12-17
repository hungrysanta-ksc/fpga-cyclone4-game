# SPDX-License-Identifier: MIT
"""Split the measured E1 wait at CPU boundaries, not at the first Lua rpc()."""
import csv,json,re,sys,hashlib
from pathlib import Path
from build_nes_verify1253 import verifier,cart,contents,optimize
from fat_nes_reuse1252 import ROOT
from schedule_nes_overlap1251 import pressure
from report_nes_overlap1251 import ms,cold,warm

def read(p):
    return json.loads(p.read_text())

def measure(path,mode,arm,*,old_decoder=None):
    data=cold(path)
    data.pop("first_poll_ms")  # The first rpc can also be a PPU write.
    data.pop("first_read_ms")  # Packet load is triggered on $6000.
    damaged=mode in ("fault","match","body")
    if old_decoder is None:old_decoder=mode=="ref"
    boot=[l.split()[0] for l in (path/"passes.log").read_text().splitlines()]
    assert boot.count("8000")==1+2*damaged and boot.count("8028")==2+4*damaged+2*old_decoder
    rows=[s.split() for s in (path/"init.log").read_text().splitlines()]
    for epoch,g in enumerate((970,972),1):
        events=[(k,int(t),int(v)) for idx,t,k,v in rows if int(idx)==epoch]
        def clocks(name):return [t for k,t,_ in events if k==name]
        def one(name):
            [t]=clocks(name)
            return t
        assert len(clocks("damage"))==len(clocks("8000"))==int(damaged)
        page=path/str(g)
        start,_,due=map(int,(page/"overlap.txt").read_text().split())
        assert one("9b00")==start
        assert (page/"receipts.bin").read_bytes()==(arm/f"fast/{g}/receipts.bin").read_bytes()
        with (page/"window.csv").open() as f:table=list(csv.DictReader(f))
        assert [(int(r["clock"]),int(r["value"])) for r in table if r["event"]=="ppu_dma" and int(r["clock"])<one("first")]==[
            (t,2048) for t in clocks("dma")] and len(clocks("dma"))==2
        polls=clocks("poll")
        first=one("first")
        assert polls[-1]>=due and first>polls[-1]
        last_ack=int([r for r in table if r["event"]=="ack"][-1]["clock"])
        data[str(g)]=dict(polls=len(polls),ready=due-start,first_poll=polls[0]-start,
                          first_byte=first-start,wait_ms=ms(first-due),ack=last_ack-start)
        if g==972 and not damaged:
            assert len(polls)==1 and polls[0]==int(table[2]["clock"]) and table[2]["event"]=="load"
            assert one("7e2186")<clocks("dma")[0]<clocks("dma")[1]<one("7e2189")
            edges=[due,one("9b60"),one("7e200a"),one("7e2115"),one("7e2186"),one("7e2189"),
                   one("7e2190"),polls[0],first]
            assert edges==sorted(edges)
            names=["verify_remaining","dispatch","spc","ppu_wram_init","dma_with_setup","ready","poll","fetch"]
            parts=dict(zip(names,[b-a for a,b in zip(edges,edges[1:])]))
            assert sum(parts.values())==first-due
            data["972"].update(verify_total=one("9b60")-start,clocks=parts,
                               ms={k:ms(v) for k,v in parts.items()})
    warnings={l for l in (path/"mesen.log").read_text(errors="replace").splitlines() if "Uninitialized" in l}
    baseline=path.with_name("ref-"+path.name.split("-")[1])
    assert warnings=={l for l in (baseline/"mesen.log").read_text(errors="replace").splitlines() if "Uninitialized" in l}
    data["uninitialized_unique"]=len(warnings)
    return data

def board(out,transform=optimize,verify=verifier):
    def tree(p):
        return {f.relative_to(p).as_posix():f.read_bytes() for f in p.rglob("*") if f.is_file()}
    current=tree(out/"inputs")
    ref=tree(ROOT.parent/"nes-window1248/fit02/inputs")
    assert [n for n in current.keys()|ref.keys() if current.get(n)!=ref.get(n)]==["sink-program.hex"]
    image=cart(contents(out/"inputs"))
    assert image==transform(cart(contents(ROOT.parent/"nes-window1248/fit02/inputs")))
    fit=out/"output_files"
    assert "0 errors" in (out/"compile.log").read_text(errors="replace")
    assert "Fitter Status : Successful" in (fit/"board.fit.summary").read_text()
    sta=(fit/"board.sta.summary").read_text()
    slacks={}
    for kind in ("Setup","Hold","Recovery","Removal","Minimum Pulse Width"):
        values=re.findall(r"Model "+kind+r" [^\n]+\nSlack : ([-.\d]+)",sta)
        slacks[kind]=min(map(float,values))
    assert min(slacks.values())>=0
    return dict(sha256=hashlib.sha256(image).hexdigest(),routine=len(verify(0x93a6)),inputs=len(current),
                slack_ns=slacks,scope="Constrained paths only. Console / SRAM pins not fully constrained.")

def report(root):
    arm=root/"arm02"
    io=read(arm/"run.json")
    assert io["receipts"]==198 and io["mail"]==["7a00ff","7a07f801fe"] and io["menu_crc32"]=="0xc014b571"
    assert io["sector_calls"]["100"]==32 and io["sector_calls"]["0"]==778 and not io["warning"]
    expiry=read(arm/"negative.json")
    assert len(expiry)==5 and all(x["new_packets"]==0 for x in expiry.values())
    results=dict(scope="Separate Mesen 65816, linked ARM/FatFs and reused 1252 input RTL traces. No physical SD or menu scanout.",
                 board=board(root/"fit01"),arm=io,expiry=expiry,stop=read(arm/"stop.json"),phases={})
    cpu=root/"cpu01"
    for lead in (6,24):
        cases={k:measure(cpu/f"{k}-{lead}",k,arm) for k in ("ref","fast","fault","match")}
        old,new=cases["ref"],cases["fast"]
        for g in ("970","972"):
            assert new[g]["ready"]==old[g]["ready"]
        assert old["972"]["wait_ms"]>new["972"]["wait_ms"] and new["972"]["ack"]<old["972"]["ack"]
        for k in ("fast","fault","match"):
            image=(cpu/f"{k}-{lead}/test.sfc").read_bytes()
            assert hashlib.sha256(image).hexdigest()==results["board"]["sha256"]
        assert new["resume_ms"]<old["resume_ms"]
        assert (cpu/f"ref-{lead}/972/window.csv").read_bytes()==(ROOT/f"chain02/fast-{lead}/972/window.csv").read_bytes()
        direct=warm(lead,cpu)
        events=f"keys01/s1-p{lead}-c1/events"
        assert (cpu/events).read_bytes()==(ROOT/"final"/events).read_bytes()
        results["phases"][lead]=dict(input1252=pressure(lead,ROOT),direct=direct,**cases)
        print(lead,new["972"],direct)
    Path("analysis/nes-window1253.json").write_bytes((json.dumps(results,indent=2)+"\n").encode())

if __name__=="__main__":report(Path(sys.argv[1]))
